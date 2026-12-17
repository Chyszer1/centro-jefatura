Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

profileDir = WshShell.ExpandEnvironmentStrings("%USERPROFILE%") & "\.gemini\antigravity\plugin_data\lirmi-jefatura-ppt\chrome_lirmi_profile"
If Not fso.FolderExists(profileDir) Then
  WshShell.Run "cmd /c mkdir """ & profileDir & """", 0, True
End If

candidates = Array( _
  "C:\Program Files\Google\Chrome\Application\chrome.exe", _
  "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe", _
  "C:\Program Files\Microsoft\Edge\Application\msedge.exe", _
  "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" _
)

exePath = ""
For Each c In candidates
  If fso.FileExists(c) Then
    exePath = c
    Exit For
  End If
Next

If exePath <> "" Then
  cmd = """" & exePath & """ --remote-debugging-port=9334 --user-data-dir=""" & profileDir & """ --no-first-run --no-default-browser-check https://reflexion.lirmi.com/"
  WshShell.Run cmd, 1, False
End If
