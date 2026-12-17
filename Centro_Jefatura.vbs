Option Explicit

Dim fso, sh
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")

Dim pluginRoot, serverPy, userProfile, dataDir, statePath, logPath, venvPyW
pluginRoot = fso.GetParentFolderName(WScript.ScriptFullName)
serverPy = fso.BuildPath(pluginRoot, "server\local_web_server.py")
userProfile = sh.ExpandEnvironmentStrings("%USERPROFILE%")
dataDir = fso.BuildPath(userProfile, ".gemini\antigravity\plugin_data\lirmi-jefatura-ppt")
If Not fso.FolderExists(dataDir) Then
    EnsureFolderTree dataDir
End If
statePath = fso.BuildPath(dataDir, "centro_jefatura_runtime.json")
logPath = fso.BuildPath(dataDir, "centro_jefatura_web.log")
venvPyW = fso.BuildPath(dataDir, ".venv\Scripts\pythonw.exe")

If Not fso.FileExists(serverPy) Then
    MsgBox "No se encontro el servidor local de Centro Jefatura en:" & vbCrLf & serverPy, vbCritical, "Centro Jefatura"
    WScript.Quit 1
End If

Dim existingPort
existingPort = ReadActivePort(statePath)
If existingPort > 0 Then
    If CheckHealth(existingPort) Then
        OpenDedicatedAppWindow existingPort
        WScript.Quit 0
    End If
End If

Dim launchCmd
launchCmd = BuildLaunchCommand(venvPyW, serverPy, dataDir)
If launchCmd = "" Then
    AppendLog logPath, "ERROR: No se encontro Python (.venv) ni uv para iniciar Centro Jefatura."
    MsgBox "No se encontro el entorno Python ni 'uv' para iniciar Centro Jefatura." & vbCrLf & _
           "Revisa el registro en:" & vbCrLf & logPath, vbCritical, "Centro Jefatura"
    WScript.Quit 1
End If

sh.CurrentDirectory = pluginRoot
sh.Run launchCmd, 0, False

Dim attempt, startedPort, ready
ready = False
For attempt = 1 To 60
    WScript.Sleep 250
    startedPort = ReadActivePort(statePath)
    If startedPort > 0 Then
        If CheckHealth(startedPort) Then
            ready = True
            Exit For
        End If
    End If
Next

If Not ready Then
    AppendLog logPath, "ERROR: El servidor no respondio a /api/health tras 15 segundos. Cmd: " & launchCmd
    MsgBox "Centro Jefatura tardo demasiado o fallo al iniciar." & vbCrLf & _
           "Consulta el registro en:" & vbCrLf & logPath, vbExclamation, "Centro Jefatura"
    WScript.Quit 1
End If

OpenDedicatedAppWindow startedPort
WScript.Quit 0


Function BuildLaunchCommand(venvPythonW, scriptPath, dDir)
    BuildLaunchCommand = ""
    If fso.FileExists(venvPythonW) Then
        BuildLaunchCommand = """" & venvPythonW & """ """ & scriptPath & """ --data-dir """ & dDir & """"
        Exit Function
    End If

    Dim uvExe
    uvExe = FindFirstInPath("where.exe uv.exe")
    If uvExe = "" Then
        uvExe = FindFirstInPath("where.exe uv")
    End If
    If uvExe <> "" Then
        BuildLaunchCommand = """" & uvExe & """ run --with fastmcp --with xlrd --with openpyxl --with requests --with websockets pythonw """ & scriptPath & """ --data-dir """ & dDir & """"
        Exit Function
    End If
End Function


Sub OpenDedicatedAppWindow(port)
    Dim url, browserExe
    url = "http://127.0.0.1:" & port & "/"
    browserExe = FindBrowserExecutable()
    If browserExe <> "" Then
        sh.Run """" & browserExe & """ --app=""" & url & """ --new-window", 1, False
    Else
        sh.Run url, 1, False
    End If
End Sub


Function FindBrowserExecutable()
    Dim pf, pf86, localApp, candidates, idx, c
    pf = sh.ExpandEnvironmentStrings("%ProgramFiles%")
    pf86 = sh.ExpandEnvironmentStrings("%ProgramFiles(x86)%")
    localApp = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%")
    candidates = Array( _
        pf & "\Google\Chrome\Application\chrome.exe", _
        pf86 & "\Google\Chrome\Application\chrome.exe", _
        localApp & "\Google\Chrome\Application\chrome.exe", _
        pf86 & "\Microsoft\Edge\Application\msedge.exe", _
        pf & "\Microsoft\Edge\Application\msedge.exe" _
    )
    For idx = 0 To UBound(candidates)
        c = candidates(idx)
        If fso.FileExists(c) Then
            FindBrowserExecutable = c
            Exit Function
        End If
    Next
    FindBrowserExecutable = ""
End Function


Function FindFirstInPath(whereCmd)
    FindFirstInPath = ""
    On Error Resume Next
    Dim tempDir, tmpFile, fullCmd, ts, output, lines, i, line
    tempDir = sh.ExpandEnvironmentStrings("%TEMP%")
    tmpFile = fso.BuildPath(tempDir, "centro_jefatura_probe_" & Replace(Replace(CStr(Timer()), ".", ""), ",", "") & ".txt")
    fullCmd = "cmd.exe /d /s /c """ & whereCmd & " > """ & tmpFile & """ 2>nul"""
    sh.Run fullCmd, 0, True
    If Err.Number = 0 And fso.FileExists(tmpFile) Then
        Set ts = fso.OpenTextFile(tmpFile, 1, False)
        If Err.Number = 0 Then
            If Not ts.AtEndOfStream Then output = ts.ReadAll()
            ts.Close
        End If
    End If
    If fso.FileExists(tmpFile) Then fso.DeleteFile tmpFile, True
    Err.Clear
    On Error GoTo 0
    If output = "" Then Exit Function
    lines = Split(Replace(output, vbCrLf, vbLf), vbLf)
    For i = 0 To UBound(lines)
        line = Trim(lines(i))
        If line <> "" And fso.FileExists(line) Then
            FindFirstInPath = line
            Exit Function
        End If
    Next
End Function


Function ReadActivePort(path)
    ReadActivePort = 0
    If Not fso.FileExists(path) Then Exit Function
    On Error Resume Next
    Dim ts, content, re, matches
    Set ts = fso.OpenTextFile(path, 1, False)
    If Err.Number <> 0 Then
        Err.Clear
        Exit Function
    End If
    content = ts.ReadAll()
    ts.Close
    Set re = New RegExp
    re.Pattern = """port""\s*:\s*(\d+)"
    re.IgnoreCase = True
    Set matches = re.Execute(content)
    If matches.Count > 0 Then
        ReadActivePort = CLng(matches(0).SubMatches(0))
    End If
    On Error GoTo 0
End Function


Function CheckHealth(port)
    CheckHealth = False
    On Error Resume Next
    Dim http, url, body
    url = "http://127.0.0.1:" & port & "/api/health"
    Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
    If Err.Number <> 0 Then
        Err.Clear
        Set http = CreateObject("MSXML2.XMLHTTP")
    Else
        http.setTimeouts 400, 400, 800, 800
    End If
    http.Open "GET", url, False
    http.Send
    If Err.Number = 0 And http.Status = 200 Then
        body = http.responseText
        If InStr(1, body, "centro-jefatura", 1) > 0 Then
            CheckHealth = True
        End If
    End If
    Err.Clear
    On Error GoTo 0
End Function


Sub EnsureFolderTree(folderPath)
    On Error Resume Next
    Dim parentDir
    parentDir = fso.GetParentFolderName(folderPath)
    If parentDir <> "" And Not fso.FolderExists(parentDir) Then
        EnsureFolderTree parentDir
    End If
    If Not fso.FolderExists(folderPath) Then
        fso.CreateFolder folderPath
    End If
    On Error GoTo 0
End Sub


Sub AppendLog(path, msg)
    On Error Resume Next
    EnsureFolderTree fso.GetParentFolderName(path)
    Dim ts
    Set ts = fso.OpenTextFile(path, 8, True)
    ts.WriteLine Now() & " [LAUNCHER] " & msg
    ts.Close
    On Error GoTo 0
End Sub
