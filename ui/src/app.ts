import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

interface StudentRow {
  name: string;
  grade: number | null;
  attendance: number | null;
}

interface ReportData {
  course: string;
  period: string;
  cutoff: string;
  classGrade: number | null;
  classAttendance: number | null;
  positive: number | null;
  negative: number | null;
  students: StudentRow[];
}

interface RankingRow {
  rank: number;
  name: string;
  value: number;
}

interface StatsData {
  total_students: number;
  with_grade: number;
  with_attendance: number;
  top_grade: RankingRow[];
  top_attendance: RankingRow[];
  grade_ties_past_10: number;
  attendance_ties_past_10: number;
  slides_count: number;
}

interface StudentDetail {
  n_lista: number | null;
  student_key?: string;
  name: string;
  grade: number | null;
  grade_s1?: number | null;
  grade_s2?: number | null;
  attendance: number | null;
  attendance_status: string;
  att_status_kind?: string;
  working_days?: number | null;
  attended_days?: number | null;
  absences?: number | null;
  absences_status?: string;
  medical_leaves?: number | null;
  medical_appts?: number | null;
  justified_days?: number | null;
  unjustified_days?: number | null;
  attendance_with_medical?: number | null;
  attendance_with_justified?: number | null;
  subjects: Record<string, number | string | null>;
  positive: number | null;
  negative: number | null;
  observations: number | null;
  interviews: number | null;
  annotations_total: number | null;
  annotations_status?: string;
  tardies: number | null;
  tardies_justified: number | null;
  tardies_time: string;
  tardies_status?: string;
  risk_alert: string;
  risk_insufficient: string;
  risk_status?: string;
}

interface AnnotationRecord {
  student: string;
  date: string;
  subject: string;
  type: string;
  kind: "positive" | "negative" | "observations" | "interviews" | string;
  motivo: string;
  category: string;
  author: string;
  detail: string;
  agreements: string;
}

interface AbsenceRecord {
  student: string;
  date: string;
  motivo: string;
  justified_by: string;
  is_justified: string;
  is_medical_leave: string;
}

interface AttendanceSummary {
  class_working_days: number | null;
  total_student_days: number;
  total_attended_days: number;
  total_absences: number;
  total_medical_leaves: number;
  total_medical_appts: number;
  total_justified: number;
  total_unjustified: number;
  pct_official: number;
  pct_calculated_official: number;
  pct_with_medical: number;
  pct_with_justified: number;
  gain_medical: number;
  gain_justified: number;
  motives_breakdown: { motivo: string; count: number }[];
  absence_records: AbsenceRecord[];
}

interface RiskStudent {
  name: string;
  insufficient_subjects: string;
  attendance: number | null;
  average: number | null;
  alert: string;
}

interface ReconciliationSource {
  key: string;
  label: string;
  present: boolean;
  status: string;
  rows_read: number;
  unique_students: number;
  matched: number;
  unmatched_base: string[];
  extra_in_source: string[];
  duplicates: string[];
  ambiguities: string[];
  withdrawn: number;
}

interface ReconciliationInfo {
  base_source: string;
  base_students_count: number;
  withdrawn_count: number;
  course_verified: boolean;
  period_verified: boolean;
  ambiguities: string[];
  sources: ReconciliationSource[];
}

interface DetailsPayload {
  start_date?: string;
  cutoff?: string;
  is_annual?: boolean;
  calif_cutoff_header?: string;
  details_stale?: boolean;
  stale_reason?: string;
  withdrawn_count?: number;
  withdrawn_names?: string[];
  subjects?: string[];
  annotations_summary?: {
    total: number | null;
    positive: number | null;
    negative: number | null;
    observations: number | null;
    interviews: number | null;
  };
  annotations_records?: AnnotationRecord[];
  tardies_summary?: {
    total_tardies: number;
    students_tardy: string;
    justified: string;
    accumulated_time: string;
    daily_avg_label: string;
    is_estimated?: boolean;
  } | null;
  attendance_summary?: AttendanceSummary | null;
  risk_students?: RiskStudent[];
  risk_source_present?: boolean;
  students_detail?: StudentDetail[];
  reconciliation?: ReconciliationInfo;
  warnings?: string[];
}

interface CourseCatalogItem {
  name: string;
  short: string;
  grupo_id: number;
}

interface SchoolConfig {
  school_name: string;
  institution_id?: number | null;
  school_year: number;
  default_course: string;
  s1_start: string;
  s1_end: string;
  s2_start: string;
  s2_end?: string;
  inactivity_minutes: number;
}

interface ExportReadiness {
  can_export_clean: boolean;
  has_blocking: boolean;
  has_critical: boolean;
  unoverridable_critical?: boolean;
  blocking: string[];
  critical: string[];
  warnings: string[];
  draft_diffs: string[];
  is_partial: boolean;
  details_stale: boolean;
}

interface SyncMeta {
  sources_detected?: {
    folder: string;
    files_scanned: number;
    grades_file: string | null;
    attendance_file: string | null;
    absences_file?: string | null;
    annotations_file: string | null;
    tardies_file?: string | null;
    risk_file?: string | null;
  };
  source_statuses?: Record<string, { status: string; detail: string }>;
  failed_sources?: string[];
  is_partial?: boolean;
  warnings?: string[];
  elapsed_s?: number;
}

interface GeneratedFile {
  name: string;
  filename?: string;
  path: string;
  uri: string;
  size_kb: number;
  modified?: string;
  audience?: string;
}

interface UpdateCheckResult {
  ok: boolean;
  repo: string;
  current_version: string;
  latest_version: string;
  tag_name?: string;
  update_available: boolean;
  release_notes?: string;
  published_at?: string;
  html_url?: string;
  asset_name?: string;
  asset_url?: string;
  exe_url?: string;
  sha256?: string;
  self_update_supported?: boolean;
  has_rollback?: boolean;
  rollback_version?: string;
  last_update_status?: { ok?: boolean; action?: string; version?: string; error?: string } | null;
  message?: string;
}

interface HistorySourceRow {
  source_key: string;
  label: string;
  file_name: string;
  status: string;
  rows_read: number;
  matched: number;
  unmatched_count: number;
  duplicates_count: number;
  ambiguities_count: number;
}

interface HistorySnapshotItem {
  id: number;
  course_id: number;
  course: string;
  school_name: string;
  school_year: number;
  period: string;
  cutoff: string;
  start_date: string;
  extracted_at: string;
  content_hash: string;
  hash_version?: number;
  revision_of_snapshot_id?: number | null;
  revision_no?: number;
  is_latest_revision?: boolean;
  is_partial: boolean;
  archived?: boolean;
  is_meeting_ref: boolean;
  meeting_label: string;
  source_label: string;
  classGrade: number | null;
  classAttendance: number | null;
  positive: number | null;
  negative: number | null;
  student_count: number;
  sources: HistorySourceRow[];
}

interface ReportVersionItem {
  id: number;
  snapshot_id: number | null;
  created_at: string;
  target_dir: string;
  course: string;
  period: string;
  cutoff: string;
  had_manual_edits: boolean;
  draft_diffs: string[];
  files: { name: string; path: string }[];
  is_meeting_ref: boolean;
  meeting_label: string;
}

interface DbBackupItem {
  name: string;
  path: string;
  size_kb: number;
  modified: string;
}

interface ComparisonResult {
  compatible: boolean;
  reason?: string;
  same_start_date?: boolean;
  range_note?: string;
  snapshot_a?: { id: number; course: string; period: string; cutoff: string; start_date: string; extracted_at: string; is_partial: boolean; classGrade: number | null; classAttendance: number | null; positive: number | null; negative: number | null };
  snapshot_b?: { id: number; course: string; period: string; cutoff: string; start_date: string; extracted_at: string; is_partial: boolean; classGrade: number | null; classAttendance: number | null; positive: number | null; negative: number | null };
  population?: { count_a: number; count_b: number; compared: number; entered: { student_key: string; name: string }[]; exited: { student_key: string; name: string }[] };
  class_deltas?: { grade_delta: number | null; att_delta: number | null; pos_delta: number | null; neg_delta: number | null };
  student_deltas?: {
    student_key: string;
    name: string;
    grade_a: number | null;
    grade_b: number | null;
    grade_delta: number | null;
    att_a: number | null;
    att_b: number | null;
    att_delta: number | null;
    neg_a: number | null;
    neg_b: number | null;
    neg_delta: number | null;
    tardies_a: number | null;
    tardies_b: number | null;
    tardies_delta: number | null;
  }[];
}

interface StudentDossier {
  student: { student_key: string; name: string; course: string; school_year: number | null; n_lista: number | null; status: string };
  latest: {
    snapshot_id: number;
    course: string;
    period: string;
    cutoff: string;
    grade: number | null;
    attendance: number | null;
    attendance_with_medical: number | null;
    attendance_with_justified: number | null;
    positive: number | null;
    negative: number | null;
    observations: number | null;
    interviews: number | null;
    tardies: number | null;
    tardies_time: string;
    risk_alert: string;
    risk_insufficient: string;
    subjects: Record<string, number | string | null>;
  } | null;
  history: {
    snapshot_id: number;
    period: string;
    cutoff: string;
    extracted_at: string;
    is_partial: boolean;
    is_meeting_ref: boolean;
    meeting_label: string;
    grade: number | null;
    attendance: number | null;
    attendance_with_justified: number | null;
    positive: number | null;
    negative: number | null;
    tardies: number | null;
    risk_alert: string;
  }[];
  subjects_evolution: {
    subject: string;
    values: { snapshot_id: number; cutoff: string; period: string; value: number | string | null }[];
  }[];
  timeline: {
    kind: string;
    event_ref?: string;
    category: string;
    date: string;
    title: string;
    subject: string;
    author: string;
    detail: string;
    agreements: string;
    cutoff: string;
  }[];
  alerts?: StudentAlertItem[];
  interviews?: StudentInterviewItem[];
  commitments?: StudentCommitmentItem[];
  referrals?: StudentReferralItem[];
}

interface AlertRuleConfig {
  rule_key: string;
  dimension: string;
  label: string;
  enabled: boolean;
  threshold: number;
  secondary_threshold: number;
  description: string;
}

interface StudentAlertItem {
  id: number;
  student_key: string;
  student_name: string;
  rule_key: string;
  dimension: string;
  severity: string;
  period: string;
  evidence: string;
  next_action: string;
  status: string;
  snooze_until: string;
  dismiss_reason: string;
  resolution_note: string;
  updated_at: string;
}

interface StudentInterviewItem {
  id: number;
  student_key: string;
  student_name: string;
  interview_date: string;
  participants: string;
  responsible: string;
  topic: string;
  linked_event_ref: string;
  notes_local: string;
  status: string;
  next_review_date: string;
}

interface StudentCommitmentItem {
  id: number;
  student_key: string;
  student_name: string;
  interview_id: number | null;
  alert_id: number | null;
  responsible: string;
  action_text: string;
  due_date: string;
  status: string;
  outcome_note: string;
  outcome_snapshot_id: number | null;
  next_review_date: string;
}

interface StudentReferralItem {
  id: number;
  student_key: string;
  student_name: string;
  target_area: string;
  referral_date: string;
  reason_summary: string;
  linked_event_ref: string;
  status: string;
  next_review_date: string;
  outcome_note: string;
}

interface AgendaItem {
  item_type: "commitment" | "interview" | "review" | "referral";
  id: number;
  student_key: string;
  student_name: string;
  date: string;
  title: string;
  responsible: string;
  status: string;
}

interface DimensionRefItem {
  snapshot_id: number;
  cutoff: string;
  period: string;
  source_label: string;
  is_partial: boolean;
}

interface AmbiguousEventItem {
  id: number;
  snapshot_id: number;
  course: string;
  period: string;
  cutoff: string;
  student_name: string;
  link_status: string;
  event_kind: string;
  event_date: string;
  title: string;
  detail: string;
  candidates: { id: number; student_key: string; canonical_name: string; n_lista: number | null }[];
}

interface StorageSummaryData {
  db_kb: number;
  downloads_kb: number;
  downloads_count: number;
  backups_kb: number;
  backups_count: number;
  courses: { id: number; course_name: string; school_year: number; archived: number; snap_count: number; enr_count: number }[];
  years: { school_year: number; course_count: number; snap_count: number; all_archived: number }[];
  exports: { name: string; path: string; size_kb: number; modified: string }[];
  backups: DbBackupItem[];
}

interface ActiveJefaturaData {
  overdue: AgendaItem[];
  agenda_upcoming: AgendaItem[];
  alerts: StudentAlertItem[];
  interviews: StudentInterviewItem[];
  commitments: StudentCommitmentItem[];
  referrals: StudentReferralItem[];
  recent_improvements: { student_key: string; name: string; grade_delta: number | null; att_delta: number | null }[];
  recent_drops: { student_key: string; name: string; grade_delta: number | null; att_delta: number | null }[];
  rules: AlertRuleConfig[];
  dimension_references?: {
    latest_integral: HistorySnapshotItem | null;
    dimensions: Record<string, DimensionRefItem | null>;
  };
  ambiguous_events?: AmbiguousEventItem[];
}

interface StudentSearchHit {
  student_key: string;
  name: string;
  course: string;
  school_year: number;
  n_lista: number | null;
  status: string;
  snapshots_count: number;
}

interface GradeBandInfo {
  band: string;
  icon: string;
  label: string;
}

interface SubjectRadarItem {
  subject: string;
  mean: number | null;
  valid_count: number;
  missing_count: number;
  total_enrolled: number;
  coverage_pct: number;
  bands: {
    destacado: number;
    adecuado: number;
    seguimiento: number;
    insuficiente: number;
    sin_dato: number;
  };
  source_label?: string;
  cutoff?: string;
}

interface HeatmapRow {
  student_key: string;
  name: string;
  n_lista: number | null;
  grade: number | null;
  grade_band: GradeBandInfo;
  cells: Record<string, { value: number | null; raw?: number | null; band: string; icon: string; label: string }>;
}

interface NeedsMatrixRow {
  student_key: string;
  name: string;
  n_lista: number | null;
  cutoff: string;
  snapshot_id: number;
  dimensions: Record<string, { state: string; icon: string; label: string; evidence: string }>;
}

interface RecognitionItem {
  id: number;
  course_id: number;
  snapshot_id: number;
  baseline_snapshot_id?: number | null;
  student_id: number;
  student_key: string;
  student_name: string;
  category: string;
  basis_summary: string;
  metric_value?: number | null;
  is_manual: number;
  tie_group: number;
  status: string;
  note: string;
  cutoff?: string;
  period?: string;
}

interface CourseGoalItem {
  id: number;
  course_id: number;
  title: string;
  category: string;
  target_description: string;
  activity_plan: string;
  next_review_date: string;
  status: string;
  review_note: string;
  meeting_snapshot_id?: number | null;
}

interface PedagogicalAnalytics {
  has_snapshot: boolean;
  snapshot_id?: number;
  course_id?: number;
  course?: string;
  period?: string;
  cutoff?: string;
  source_label?: string;
  official_class_grade?: number | null;
  computed_overall_mean?: number | null;
  valid_overall_count?: number;
  total_enrolled?: number;
  subjects_radar: SubjectRadarItem[];
  heatmap_rows: HeatmapRow[];
  needs_matrix: NeedsMatrixRow[];
  attendance_patterns: {
    has_verified_dates: boolean;
    verified_events_count: number;
    weekdays: { day: string; count: number }[];
    months: { month: string; count: number }[];
    streaks: { student_key: string; student_name: string; days: number; start_date: string; end_date: string; motives: string[] }[];
  };
  tardies_patterns: { has_individual_dates: boolean; message: string };
  recognitions: RecognitionItem[];
  goals: CourseGoalItem[];
}

interface AttendanceSimulationRow {
  student_key: string;
  name: string;
  official_attendance: number | null;
  att_with_justified: number | null;
  working_days: number | null;
  attended_days: number | null;
  days_origin: string;
  projected_total_days: number | null;
  max_reachable_pct: number | null;
  needed_days: number | null;
  sim_status: string;
  sim_label: string;
}

interface AttendanceSimulation {
  has_snapshot: boolean;
  snapshot_id?: number;
  course?: string;
  cutoff?: string;
  cutoff_iso?: string;
  s2_end?: string;
  target_pct: number;
  remaining_days: number | null;
  remaining_origin: string;
  disclaimer: string;
  rows: AttendanceSimulationRow[];
}

interface DashboardPayload {
  has_data: boolean;
  is_demo: boolean;
  updated_at: string;
  source_label: string;
  official_source_label?: string;
  official_updated_at?: string;
  has_manual_edits?: boolean;
  draft_diffs?: string[];
  details_stale?: boolean;
  sync_meta?: SyncMeta | null;
  export_readiness?: ExportReadiness | null;
  report: ReportData | null;
  stats: StatsData | null;
  details?: DetailsPayload | null;
  out_dir: string;
  sync_folder?: string;
  school_config?: SchoolConfig;
  courses_catalog?: CourseCatalogItem[];
  existing_files: GeneratedFile[];
  has_backup?: boolean;
  backup_info?: { backed_up_at?: string; course?: string; period?: string; cutoff?: string } | null;
  downloads_count?: number;
  history_snapshots?: HistorySnapshotItem[];
  report_versions?: ReportVersionItem[];
  db_backups?: DbBackupItem[];
  active_jefatura?: ActiveJefaturaData;
  pedagogical?: PedagogicalAnalytics;
  attendance_simulation?: AttendanceSimulation;
  storage_summary?: StorageSummaryData;
  current_snapshot_id?: number | null;
  target_dir?: string;
  sync_status?: string;
  sync_message?: string;
  app_version?: string;
  github_repo?: string;
  self_update_supported?: boolean;
  has_rollback?: boolean;
  rollback_version?: string;
  last_update_status?: { ok?: boolean; action?: string; version?: string; error?: string } | null;
}

type TabKey =
  | "resumen"
  | "hoy"
  | "analisis"
  | "asistencia"
  | "estudiantes"
  | "anotaciones"
  | "atrasos"
  | "rankings"
  | "historial"
  | "nomina"
  | "salidas";

const todayFormatted = (): string => {
  const d = new Date();
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  return `${dd}-${mm}-${d.getFullYear()}`;
};

const activeSchoolYear = (): string => {
  const cfgYr = state.dash?.school_config?.school_year;
  return String(cfgYr || new Date().getFullYear());
};

const defaultDatesForPeriod = (period: string, currentCutoff: string): { start: string; cutoff: string } => {
  const m = currentCutoff.match(/(\d{4})/);
  const yr = m ? m[1] : activeSchoolYear();
  const cfg = state.dash?.school_config;
  const s1Start = cfg?.s1_start && cfg.s1_start.includes(yr) ? cfg.s1_start : `04-03-${yr}`;
  const s1End = cfg?.s1_end && cfg.s1_end.includes(yr) ? cfg.s1_end : `03-07-${yr}`;
  const s2Start = cfg?.s2_start && cfg.s2_start.includes(yr) ? cfg.s2_start : `27-07-${yr}`;
  const pLow = period.toLowerCase();
  if (pLow.includes("primer")) {
    return { start: s1Start, cutoff: s1End };
  }
  if (pLow.includes("año") || pLow.includes("anual") || pLow.includes("todos")) {
    return { start: s1Start, cutoff: todayFormatted() };
  }
  return { start: s2Start, cutoff: todayFormatted() };
};

const parseDmyTimestamp = (val: string): number | null => {
  const m = val.trim().match(/^(\d{2})[-/](\d{2})[-/](\d{4})$/);
  if (!m) return null;
  const dt = new Date(Number(m[3]), Number(m[2]) - 1, Number(m[1]));
  if (dt.getFullYear() !== Number(m[3]) || dt.getMonth() !== Number(m[2]) - 1 || dt.getDate() !== Number(m[1])) {
    return null;
  }
  return dt.getTime();
};

const state: {
  dash: DashboardPayload | null;
  draft: ReportData | null;
  dirty: boolean;
  tab: TabKey;
  openPopover: "sync" | "load" | "files" | "update" | null;
  activeModal: "pre_export" | "config" | "clear" | "dossier" | null;
  allowCriticalExport: boolean;
  anonymousExport: boolean;
  privacyMode: "privado" | "reunion" | "anonimo";
  projectorMode: boolean;
  rectifyTargets: Record<number, string>;
  rectifyReasons: Record<number, string>;
  adminPending: { action: string; targetId: string; targetYear?: number; preview: string } | null;
  locked: boolean;
  showReconcil: boolean;
  dossier: StudentDossier | null;
  dossierForm: "none" | "interview" | "commitment" | "referral";
  ivDate: string;
  ivResp: string;
  ivPart: string;
  ivTopic: string;
  ivRef: string;
  ivNotes: string;
  ivNextRev: string;
  cmResp: string;
  cmAction: string;
  cmDue: string;
  cmNextRev: string;
  cmAlertId: number | null;
  rfArea: string;
  rfReason: string;
  rfNextRev: string;
  hoySubTab: "agenda" | "alertas" | "seguimiento" | "reglas";
  alertDimFilter: string;
  alertStatusFilter: string;
  alertDismissId: number | null;
  alertDismissReason: string;
  outcomeCommitId: number | null;
  outcomeStatus: string;
  outcomeNote: string;
  rulesDraft: AlertRuleConfig[];
  globalSearch: string;
  globalSearchHits: StudentSearchHit[];
  compareAId: string;
  compareBId: string;
  comparison: ComparisonResult | null;
  outDirDraft: string;
  syncFolderDraft: string;
  syncCourse: string;
  syncPeriod: string;
  syncStartDate: string;
  syncCutoff: string;
  cfgSchoolName: string;
  cfgYear: string;
  cfgDefaultCourse: string;
  cfgS1Start: string;
  cfgS1End: string;
  cfgS2Start: string;
  cfgS2End: string;
  cfgInactivityMin: string;
  simTargetPct: string;
  simRemainingDays: string;
  customSimulation: AttendanceSimulation | null;
  analisisSubTab: "radar" | "matriz" | "patrones" | "reconocimientos";
  heatSubjFilter: string;
  heatBandFilter: string;
  heatSearch: string;
  matrixSearch: string;
  matrixFilter: "all" | "apoyo" | "pendiente" | "ok";
  recogBaselineId: string;
  recogSuggestedResult: { progress_blocked?: boolean; progress_blocked_reason?: string } | null;
  recogStudentKey: string;
  recogCat: string;
  recogBasis: string;
  recogNote: string;
  goalTitle: string;
  goalCat: string;
  goalTarget: string;
  goalPlan: string;
  goalDue: string;
  traspasoTemplateDraft: string;
  traspasoResult: {
    output_path?: string;
    filename?: string;
    filled_sections?: string[];
    blank_sections?: string[];
  } | null;
  search: string;
  detailSearch: string;
  detailFilter: "all" | "risk" | "neg" | "tardy";
  selectedStudentName: string;
  attSearch: string;
  attFilter: "all" | "med" | "just" | "low85" | "rescued85";
  annSearch: string;
  annKindFilter: "all" | "positive" | "negative" | "observations" | "interviews";
  annStudentFilter: string;
  busy: boolean;
  toast: string;
  toastTone: "info" | "ok" | "error";
  caps: Record<string, unknown>;
  darkMode: boolean;
  jsonPasteDraft: string;
  updateInfo: UpdateCheckResult | null;
} = {
  dash: null,
  draft: null,
  dirty: false,
  tab: "resumen",
  openPopover: null,
  activeModal: null,
  allowCriticalExport: false,
  anonymousExport: false,
  privacyMode: "privado",
  projectorMode: false,
  rectifyTargets: {},
  rectifyReasons: {},
  adminPending: null,
  locked: false,
  showReconcil: false,
  dossier: null,
  dossierForm: "none",
  ivDate: todayFormatted(),
  ivResp: "Docente jefe",
  ivPart: "Apoderado / Estudiante",
  ivTopic: "",
  ivRef: "",
  ivNotes: "",
  ivNextRev: "",
  cmResp: "Estudiante / Apoderado",
  cmAction: "",
  cmDue: todayFormatted(),
  cmNextRev: "",
  cmAlertId: null,
  rfArea: "Convivencia Escolar",
  rfReason: "",
  rfNextRev: "",
  hoySubTab: "agenda",
  alertDimFilter: "all",
  alertStatusFilter: "active",
  alertDismissId: null,
  alertDismissReason: "",
  outcomeCommitId: null,
  outcomeStatus: "fulfilled",
  outcomeNote: "",
  rulesDraft: [],
  globalSearch: "",
  globalSearchHits: [],
  compareAId: "",
  compareBId: "",
  comparison: null,
  outDirDraft: "",
  syncFolderDraft: "",
  syncCourse: "",
  syncPeriod: `Segundo semestre ${new Date().getFullYear()}`,
  syncStartDate: `27-07-${new Date().getFullYear()}`,
  syncCutoff: todayFormatted(),
  cfgSchoolName: "Colegio Santa María",
  cfgYear: String(new Date().getFullYear()),
  cfgDefaultCourse: "",
  cfgS1Start: `04-03-${new Date().getFullYear()}`,
  cfgS1End: `03-07-${new Date().getFullYear()}`,
  cfgS2Start: `27-07-${new Date().getFullYear()}`,
  cfgS2End: `18-12-${new Date().getFullYear()}`,
  cfgInactivityMin: "0",
  simTargetPct: "85",
  simRemainingDays: "",
  customSimulation: null,
  analisisSubTab: "radar",
  heatSubjFilter: "",
  heatBandFilter: "all",
  heatSearch: "",
  matrixSearch: "",
  matrixFilter: "all",
  recogBaselineId: "",
  recogSuggestedResult: null,
  recogStudentKey: "",
  recogCat: "seleccion_docente",
  recogBasis: "",
  recogNote: "",
  goalTitle: "",
  goalCat: "meta_colectiva",
  goalTarget: "",
  goalPlan: "",
  goalDue: "",
  traspasoTemplateDraft: "",
  traspasoResult: null,
  search: "",
  detailSearch: "",
  detailFilter: "all",
  selectedStudentName: "",
  attSearch: "",
  attFilter: "all",
  annSearch: "",
  annKindFilter: "all",
  annStudentFilter: "",
  busy: false,
  toast: "",
  toastTone: "info",
  caps: {},
  darkMode: false,
  jsonPasteDraft: "",
  updateInfo: null,
};

const app = new App({ name: "Centro Jefatura CSM", version: "2.1.0" }, {});

const ICONS = {
  refresh: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>`,
  chevron: `<svg class="fp-ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`,
  external: `<svg class="fp-ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>`,
  upload: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>`,
  ppt: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 18v3"/><path d="M8 10h3a2 2 0 0 1 0 4H8z"/></svg>`,
  folder: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>`,
  sparkles: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/></svg>`,
  trash: `<svg class="fp-ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg>`,
  sun: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>`,
  globe: `<svg class="fp-ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`,
};

const SHIELD_SVG = `<svg class="fp-mark" viewBox="0 0 128 128" aria-hidden="true">
  <path d="M22 18 H106 V68 C106 95 64 112 64 112 C64 112 22 95 22 68 Z" fill="#202060" stroke="#E0C020" stroke-width="6" stroke-linejoin="round"/>
  <path d="M32 28 H96 V66 C96 87 64 101 64 101 C64 101 32 87 32 66 Z" fill="#FCFAF5"/>
  <path d="M64 28 V101" stroke="#E0C020" stroke-width="4"/>
  <path d="M32 58 H96" stroke="#E0C020" stroke-width="4"/>
  <path d="M48 39 L51 45 L58 46 L53 50 L54 57 L48 53 L42 57 L43 50 L38 46 L45 45 Z" fill="#202060"/>
  <rect x="70" y="38" width="16" height="4.5" rx="2" fill="#202060"/>
  <rect x="70" y="46" width="12" height="4.5" rx="2" fill="#E0C020"/>
  <path d="M40 72 H58 V77 H40 Z M40 81 H54 V86 H40 Z" fill="#202060"/>
  <path d="M70 72 H88 V77 H70 Z M74 81 H88 V86 H74 Z" fill="#202060"/>
</svg>`;

function esc(v: unknown): string {
  return String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function fmtNum(v: number | null | undefined, maxDecimals = 2): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "Sin dato";
  const clean = Number(v.toFixed(maxDecimals));
  return new Intl.NumberFormat("es-CL", { maximumFractionDigits: maxDecimals }).format(clean);
}

function cloneReport(r: ReportData | null): ReportData | null {
  return r ? JSON.parse(JSON.stringify(r)) : null;
}

function setToast(msg: string, tone: "info" | "ok" | "error" = "info"): void {
  state.toast = msg;
  state.toastTone = tone;
}

function applyTheme(theme?: string): void {
  const mode = theme === "dark" ? "dark" : "light";
  state.darkMode = mode === "dark";
  document.documentElement.setAttribute("data-theme", mode);
  if (theme === "light" || theme === "dark") {
    applyDocumentTheme(theme);
  }
}

async function callServer<T = DashboardPayload>(
  name: string,
  args: Record<string, unknown> = {}
): Promise<T | null> {
  state.busy = true;
  render();
  try {
    const res = await app.callServerTool({ name, arguments: args });
    if (res.isError) {
      const txt = res.content?.find((c) => c.type === "text")?.text || "Error en servidor";
      setToast(txt, "error");
      return null;
    }
    return (res.structuredContent as T) || null;
  } catch (err) {
    setToast(err instanceof Error ? err.message : String(err), "error");
    return null;
  } finally {
    state.busy = false;
    render();
  }
}

function syncDash(payload: DashboardPayload | null): void {
  if (!payload) return;
  state.dash = payload;
  if (!state.dirty) {
    state.draft = cloneReport(payload.report);
  }
  if (!state.outDirDraft && payload.out_dir) {
    state.outDirDraft = payload.out_dir;
  }
  if (!state.syncFolderDraft && payload.sync_folder) {
    state.syncFolderDraft = payload.sync_folder;
  }
  const cfg = payload.school_config;
  if (cfg) {
    state.cfgSchoolName = cfg.school_name || state.cfgSchoolName;
    state.cfgYear = String(cfg.school_year || activeSchoolYear());
    state.cfgDefaultCourse = cfg.default_course || "";
    state.cfgS1Start = cfg.s1_start || state.cfgS1Start;
    state.cfgS1End = cfg.s1_end || state.cfgS1End;
    state.cfgS2Start = cfg.s2_start || state.cfgS2Start;
    state.cfgS2End = cfg.s2_end || state.cfgS2End;
    state.cfgInactivityMin = String(cfg.inactivity_minutes ?? 0);
    if (!state.syncCourse && cfg.default_course) {
      state.syncCourse = cfg.default_course;
    }
    if (!payload.has_data) {
      const yr = String(cfg.school_year || new Date().getFullYear());
      if (!state.syncPeriod || state.syncPeriod.endsWith(String(new Date().getFullYear()))) {
        state.syncPeriod = `Segundo semestre ${yr}`;
      }
      const d = defaultDatesForPeriod(state.syncPeriod, state.syncCutoff);
      state.syncStartDate = d.start;
      state.syncCutoff = d.cutoff;
    }
  }
  if (payload.report && !payload.is_demo) {
    state.syncCourse = payload.report.course;
    state.syncPeriod = payload.report.period;
    state.syncCutoff = payload.report.cutoff;
    if (payload.details?.start_date) {
      state.syncStartDate = payload.details.start_date;
    } else {
      state.syncStartDate = defaultDatesForPeriod(payload.report.period, payload.report.cutoff).start;
    }
  }
  if (payload.active_jefatura?.rules && (state.rulesDraft.length === 0 || state.tab !== "hoy" || state.hoySubTab !== "reglas")) {
    state.rulesDraft = JSON.parse(JSON.stringify(payload.active_jefatura.rules));
  }
  resetInactivityTimer();
}

let inactivityTimerId: number | null = null;
function resetInactivityTimer(): void {
  if (inactivityTimerId !== null) {
    window.clearTimeout(inactivityTimerId);
    inactivityTimerId = null;
  }
  const mins = Number(state.dash?.school_config?.inactivity_minutes ?? 0);
  if (mins > 0 && !state.locked) {
    inactivityTimerId = window.setTimeout(() => {
      state.locked = true;
      state.openPopover = null;
      state.activeModal = null;
      render();
    }, mins * 60_000);
  }
}

async function refreshDashboard(): Promise<void> {
  const res = await callServer<DashboardPayload>("get_jefatura_dashboard", {
    out_dir: state.outDirDraft || "",
  });
  if (res) {
    state.dirty = false;
    syncDash(res);
  }
  render();
}

async function handleLaunchChromeLirmi(): Promise<void> {
  const res = await callServer<{ status?: string; message?: string }>("launch_lirmi_cdp", {});
  if (res) {
    setToast(res.message || "Chrome Lirmi abierto.", res.status === "NO_BROWSER" ? "error" : "info");
  }
  render();
}

async function handleCheckUpdates(): Promise<void> {
  const res = await callServer<UpdateCheckResult>("check_app_updates", {});
  if (res) {
    state.updateInfo = res;
    setToast(res.message || "Verificación completada.", res.update_available ? "ok" : "info");
  }
  render();
}

async function handleApplyUpdate(): Promise<void> {
  const res = await callServer<{ ok?: boolean; restarting?: boolean; message?: string; html_url?: string; exe_url?: string }>("apply_app_update", {});
  if (!res) {
    render();
    return;
  }
  setToast(res.message || "Actualizando...", res.ok ? "ok" : "info");
  render();
  if (res.restarting) {
    window.setTimeout(() => {
      window.location.reload();
    }, 3500);
  }
}

async function handleRollbackUpdate(): Promise<void> {
  const res = await callServer<{ ok?: boolean; restarting?: boolean; message?: string }>("rollback_app_update", {});
  if (!res) {
    render();
    return;
  }
  setToast(res.message || "Restaurando versión anterior...", res.ok ? "ok" : "info");
  render();
  if (res.restarting) {
    window.setTimeout(() => {
      window.location.reload();
    }, 3500);
  }
}

async function handleFastSyncCdp(onlySources?: string[]): Promise<void> {
  const course = state.syncCourse.trim();
  if (!course) {
    state.openPopover = state.dash?.has_data ? "sync" : null;
    setToast("Selecciona explícitamente el curso de jefatura antes de sincronizar.", "error");
    render();
    return;
  }
  const tsStart = parseDmyTimestamp(state.syncStartDate);
  const tsCut = parseDmyTimestamp(state.syncCutoff);
  if ((state.syncStartDate.trim() && tsStart === null) || (state.syncCutoff.trim() && tsCut === null)) {
    setToast("Usa formato DD-MM-AAAA en las fechas de inicio y corte.", "error");
    render();
    return;
  }
  if (tsStart !== null && tsCut !== null && tsStart > tsCut) {
    setToast("La fecha de inicio no puede ser posterior a la fecha de corte.", "error");
    render();
    return;
  }

  const args: Record<string, unknown> = {
    course,
    period: state.syncPeriod.trim(),
    start_date: state.syncStartDate.trim(),
    cutoff: state.syncCutoff.trim(),
  };
  if (onlySources && onlySources.length) {
    args.only_sources = onlySources;
  }
  const res = await callServer<DashboardPayload>("sync_jefatura_fast_cdp", args);
  if (!res) {
    render();
    return;
  }
  if (res.sync_status && res.sync_status !== "OK") {
    setToast(
      res.sync_message || "Abre Chrome Lirmi e inicia sesión antes de sincronizar.",
      res.sync_status === "AUTH_REQUIRED" || res.sync_status === "NO_CDP" ? "info" : "error"
    );
    render();
    return;
  }
  state.dirty = false;
  state.openPopover = null;
  syncDash(res);
  const warnCount = res.sync_meta?.warnings?.length || 0;
  setToast(
    res.sync_message ||
      (warnCount
        ? `Sincronizado con ${warnCount} aviso(s).`
        : "Sincronización rápida desde Lirmi completada."),
    warnCount ? "info" : "ok"
  );
  render();
}

async function handleSyncExportsFolder(): Promise<void> {
  const folder = state.syncFolderDraft.trim();
  if (!folder) {
    setToast("Indica la carpeta donde guardaste las exportaciones de Lirmi (.xls/.xlsx/.csv).", "error");
    render();
    return;
  }
  const res = await callServer<DashboardPayload>("sync_from_lirmi_exports", {
    folder_path: folder,
    course: state.syncCourse.trim(),
    period: state.syncPeriod.trim(),
    cutoff: state.syncCutoff.trim(),
  });
  if (res) {
    state.dirty = false;
    state.openPopover = null;
    syncDash(res);
    const warnCount = res.sync_meta?.warnings?.length || 0;
    setToast(
      warnCount
        ? `Exportaciones procesadas con ${warnCount} aviso(s). Revisa Resumen/Nómina.`
        : "Sincronización desde exportaciones Lirmi completada.",
      warnCount ? "info" : "ok"
    );
  }
  render();
}

function buildLirmiBrowserPrompt(): string {
  const catalog = state.dash?.courses_catalog || [];
  const matched = catalog.find((c) => c.name.toLowerCase() === state.syncCourse.trim().toLowerCase());
  const grupoHint = matched ? ` (grupo_id ${matched.grupo_id})` : "";
  return (
    `Usa las skills lirmi-jefatura-ppt y lirmi-auto en modo SOLO LECTURA para sincronizar desde Lirmi los datos de mi jefatura:\n` +
    `- Establecimiento: Colegio Santa María\n` +
    `- Curso: ${state.syncCourse}${grupoHint}\n` +
    `- Período: ${state.syncPeriod}\n` +
    `- Fecha de corte: ${state.syncCutoff}\n\n` +
    `Pasos:\n` +
    `1. Abre https://inicio.lirmi.com/ en el subagente browser (detente si pide login para que yo inicie sesión).\n` +
    `2. Obtén las cifras oficiales del período (solo lectura): promedio general del curso y por estudiante activo, asistencia acumulada oficial del curso y por estudiante activo, y conteos totales de anotaciones positivas y negativas.\n` +
    `3. Carga el resultado validado en Centro Jefatura llamando a load_jefatura_json.`
  );
}

async function handleSyncViaBrowser(): Promise<void> {
  state.openPopover = null;
  await sendPromptToChat(buildLirmiBrowserPrompt());
}

async function handleLoadDemo(): Promise<void> {
  state.openPopover = null;
  const res = await callServer<DashboardPayload>("load_demo_sample");
  if (res) {
    state.dirty = false;
    syncDash(res);
    setToast("Ejemplo ficticio cargado. Puedes explorar todas las vistas o generar PPTX de prueba.", "ok");
  }
  render();
}

async function handleClearData(scope = "session"): Promise<void> {
  state.openPopover = null;
  state.activeModal = null;
  const res = await callServer<DashboardPayload>("clear_jefatura_data", { scope });
  if (res) {
    state.dirty = false;
    state.draft = cloneReport(res.report);
    state.selectedStudentName = "";
    syncDash(res);
    setToast(
      scope === "downloads"
        ? "Descargas temporales eliminadas (sesión actual conservada)."
        : scope === "draft_only"
        ? "Ajustes manuales descartados; se restauró el corte oficial."
        : "Datos temporales de sesión eliminados.",
      "info"
    );
  }
  render();
}

async function handleRestoreOfficial(): Promise<void> {
  const res = await callServer<DashboardPayload>("restore_official_report");
  if (res) {
    state.dirty = false;
    syncDash(res);
    setToast("Corte oficial original restaurado.", "ok");
  }
  render();
}

async function handleRestoreBackup(): Promise<void> {
  const res = await callServer<DashboardPayload>("restore_last_valid_snapshot");
  if (res) {
    state.dirty = false;
    syncDash(res);
    setToast("Último corte respaldado restaurado.", "ok");
  }
  render();
}

async function handleOpenDossier(studentKey: string, studentName: string, courseName = ""): Promise<void> {
  if (state.projectorMode) {
    setToast("Desactiva Modo Proyector para abrir fichas individuales.", "info");
    render();
    return;
  }
  const res = await callServer<{ found?: boolean; dossier?: StudentDossier }>("get_student_dossier", {
    student_key: studentKey,
    student_name: studentName,
    course_name: courseName || state.dash?.report?.course || "",
  });
  if (res?.found && res.dossier) {
    state.dossier = res.dossier;
    state.dossierForm = "none";
    state.outcomeCommitId = null;
    state.alertDismissId = null;
    state.activeModal = "dossier";
  } else {
    setToast("Aún no hay ficha histórica registrada en SQLite para ese estudiante.", "info");
  }
  render();
}

function resetCourseViewState(): void {
  state.dossier = null;
  if (state.activeModal === "dossier") state.activeModal = null;
  state.selectedStudentName = "";
  state.globalSearch = "";
  state.globalSearchHits = [];
  state.comparison = null;
  state.compareAId = "";
  state.compareBId = "";
  state.annStudentFilter = "";
  state.detailSearch = "";
  state.attSearch = "";
  state.customSimulation = null;
  state.recogSuggestedResult = null;
  state.recogBaselineId = "";
  state.traspasoResult = null;
}

function setPrivacyMode(mode: "privado" | "reunion" | "anonimo"): void {
  state.privacyMode = mode;
  state.projectorMode = mode !== "privado";
  if (mode !== "privado") {
    state.dossier = null;
    if (state.activeModal === "dossier") state.activeModal = null;
    state.selectedStudentName = "";
    state.globalSearchHits = [];
    state.openPopover = null;
  }
}

async function handleRectifyEventLink(eventId: number): Promise<void> {
  const sk = state.rectifyTargets[eventId] || "";
  const reason = (state.rectifyReasons[eventId] || "").trim();
  if (!sk || !reason) {
    setToast("Selecciona el estudiante correcto e indica el motivo de rectificación.", "error");
    render();
    return;
  }
  const res = await callServer<DashboardPayload>("rectify_event_link", {
    event_id: eventId,
    student_key: sk,
    reason,
  });
  if (res) {
    delete state.rectifyTargets[eventId];
    delete state.rectifyReasons[eventId];
    syncDash(res);
    setToast("Vínculo de evento rectificado con trazabilidad.", "ok");
  }
  render();
}

async function handleAdminPreview(action: string, targetId: string, targetYear?: number): Promise<void> {
  const res = await callServer<DashboardPayload & { admin_result?: { message?: string } }>("admin_manage_storage", {
    action,
    target_id: targetId,
    target_year: targetYear ?? null,
    out_dir: state.outDirDraft || "",
    dry_run: true,
  });
  if (res?.admin_result?.message) {
    state.adminPending = { action, targetId, targetYear, preview: res.admin_result.message };
  }
  render();
}

async function handleAdminConfirm(): Promise<void> {
  if (!state.adminPending) return;
  const { action, targetId, targetYear } = state.adminPending;
  const res = await callServer<DashboardPayload & { admin_result?: { message?: string } }>("admin_manage_storage", {
    action,
    target_id: targetId,
    target_year: targetYear ?? null,
    out_dir: state.outDirDraft || "",
    dry_run: false,
  });
  if (res) {
    state.adminPending = null;
    syncDash(res);
    setToast(res.admin_result?.message || "Operación administrativa ejecutada.", "ok");
  }
  render();
}

async function handleLoadHistorySnapshot(snapshotId: number): Promise<void> {
  const res = await callServer<DashboardPayload>("load_history_snapshot", { snapshot_id: snapshotId });
  if (res) {
    resetCourseViewState();
    state.dirty = false;
    syncDash(res);
    state.tab = "resumen";
    setToast(`Corte histórico #${snapshotId} cargado en pantalla.`, "ok");
  }
  render();
}

async function handleCompareSnapshots(): Promise<void> {
  const a = Number(state.compareAId);
  const b = Number(state.compareBId);
  if (!a || !b) {
    setToast("Selecciona dos cortes del historial para comparar.", "error");
    render();
    return;
  }
  const res = await callServer<ComparisonResult>("compare_history_snapshots", {
    snapshot_a_id: a,
    snapshot_b_id: b,
  });
  if (res) {
    state.comparison = res;
    if (!res.compatible && res.reason) {
      setToast(res.reason, "info");
    }
  }
  render();
}

async function handleToggleMeetingRef(snapshotId: number, currentRef: boolean): Promise<void> {
  const res = await callServer<DashboardPayload>("mark_meeting_reference", {
    snapshot_id: snapshotId,
    is_ref: !currentRef,
    label: "",
  });
  if (res) {
    syncDash(res);
    setToast(!currentRef ? "Corte marcado como referencia para reunión." : "Marca de reunión quitada.", "ok");
  }
  render();
}

async function handleBackupHistoryDb(): Promise<void> {
  const res = await callServer<DashboardPayload & { backup_created?: DbBackupItem }>("backup_history_db", { reason: "manual" });
  if (res) {
    syncDash(res);
    setToast(`Respaldo SQLite creado: ${res.backup_created?.name || "OK"}`, "ok");
  }
  render();
}

async function handleRestoreHistoryDb(backupPath: string): Promise<void> {
  const res = await callServer<DashboardPayload & { restore_result?: { restored_from?: string; snapshots_count?: number } }>(
    "restore_history_db",
    { backup_path: backupPath }
  );
  if (res) {
    state.comparison = null;
    syncDash(res);
    setToast(
      `Base restaurada desde ${res.restore_result?.restored_from || "respaldo"} (${res.restore_result?.snapshots_count ?? 0} cortes).`,
      "ok"
    );
  }
  render();
}

async function handleGlobalStudentSearch(q: string): Promise<void> {
  state.globalSearch = q;
  if (!q.trim()) {
    state.globalSearchHits = [];
    render();
    return;
  }
  const res = await callServer<{ items?: StudentSearchHit[] }>("search_history_students", {
    query: q.trim(),
    course_name: "",
  });
  if (res?.items) {
    state.globalSearchHits = res.items;
  }
  render();
}

async function refreshDossierIfOpen(): Promise<void> {
  if (state.activeModal === "dossier" && state.dossier) {
    const res = await callServer<{ found?: boolean; dossier?: StudentDossier }>("get_student_dossier", {
      student_key: state.dossier.student.student_key,
      student_name: state.dossier.student.name,
      course_name: state.dossier.student.course,
    });
    if (res?.found && res.dossier) {
      state.dossier = res.dossier;
    }
  }
}

async function handleUpdateAlertStatus(
  alertId: number,
  action: "review" | "snooze" | "dismiss" | "close" | "reopen",
  reason = ""
): Promise<void> {
  let snoozeUntil = "";
  if (action === "snooze") {
    const d = new Date(Date.now() + 7 * 86400_000);
    snoozeUntil = `${String(d.getDate()).padStart(2, "0")}-${String(d.getMonth() + 1).padStart(2, "0")}-${d.getFullYear()}`;
  }
  const res = await callServer<DashboardPayload>("update_alert_status", {
    alert_id: alertId,
    action,
    reason,
    snooze_until: snoozeUntil,
  });
  if (res) {
    state.alertDismissId = null;
    state.alertDismissReason = "";
    syncDash(res);
    await refreshDossierIfOpen();
    setToast(`Alerta #${alertId} actualizada.`, "ok");
  }
  render();
}

async function handleSaveAlertRules(): Promise<void> {
  const res = await callServer<DashboardPayload>("save_alert_rules", { rules: state.rulesDraft });
  if (res) {
    syncDash(res);
    state.rulesDraft = JSON.parse(JSON.stringify(res.active_jefatura?.rules || []));
    setToast("Reglas de alerta guardadas y re-evaluadas.", "ok");
  }
  render();
}

async function handleSaveStudentInterview(): Promise<void> {
  if (!state.dossier) return;
  const res = await callServer<DashboardPayload>("save_student_interview", {
    student_key: state.dossier.student.student_key,
    student_name: state.dossier.student.name,
    course_name: state.dossier.student.course,
    interview_date: state.ivDate.trim(),
    participants: state.ivPart.trim(),
    responsible: state.ivResp.trim(),
    topic: state.ivTopic.trim(),
    linked_event_ref: state.ivRef.trim(),
    notes_local: state.ivNotes.trim(),
    status: "scheduled",
    next_review_date: state.ivNextRev.trim(),
  });
  if (res) {
    state.dossierForm = "none";
    state.ivTopic = "";
    state.ivNotes = "";
    state.ivRef = "";
    syncDash(res);
    await refreshDossierIfOpen();
    setToast("Entrevista agendada en seguimiento local.", "ok");
  }
  render();
}

async function handleSaveStudentCommitment(): Promise<void> {
  if (!state.dossier) return;
  const res = await callServer<DashboardPayload>("save_student_commitment", {
    student_key: state.dossier.student.student_key,
    student_name: state.dossier.student.name,
    course_name: state.dossier.student.course,
    alert_id: state.cmAlertId,
    responsible: state.cmResp.trim(),
    action_text: state.cmAction.trim(),
    due_date: state.cmDue.trim(),
    next_review_date: state.cmNextRev.trim() || state.cmDue.trim(),
  });
  if (res) {
    state.dossierForm = "none";
    state.cmAction = "";
    state.cmAlertId = null;
    syncDash(res);
    await refreshDossierIfOpen();
    setToast("Compromiso asignado y visible en agenda.", "ok");
  }
  render();
}

async function handleUpdateCommitmentOutcome(commitId: number): Promise<void> {
  const res = await callServer<DashboardPayload>("update_commitment_outcome", {
    commitment_id: commitId,
    status: state.outcomeStatus,
    outcome_note: state.outcomeNote.trim(),
  });
  if (res) {
    state.outcomeCommitId = null;
    state.outcomeNote = "";
    syncDash(res);
    await refreshDossierIfOpen();
    setToast("Resultado de compromiso registrado.", "ok");
  }
  render();
}

async function handleSaveStudentReferral(): Promise<void> {
  if (!state.dossier) return;
  const res = await callServer<DashboardPayload>("save_student_referral", {
    student_key: state.dossier.student.student_key,
    student_name: state.dossier.student.name,
    course_name: state.dossier.student.course,
    target_area: state.rfArea.trim(),
    referral_date: todayFormatted(),
    reason_summary: state.rfReason.trim(),
    next_review_date: state.rfNextRev.trim(),
  });
  if (res) {
    state.dossierForm = "none";
    state.rfReason = "";
    syncDash(res);
    await refreshDossierIfOpen();
    setToast("Derivación interna registrada.", "ok");
  }
  render();
}

async function handleUpdateReferralStatus(referralId: number, status: string): Promise<void> {
  const res = await callServer<DashboardPayload>("update_referral_status", {
    referral_id: referralId,
    status,
  });
  if (res) {
    syncDash(res);
    await refreshDossierIfOpen();
    setToast(`Derivación #${referralId} actualizada.`, "ok");
  }
  render();
}

async function handleSaveSchoolConfig(): Promise<void> {
  const res = await callServer<DashboardPayload>("save_school_config", {
    school_name: state.cfgSchoolName.trim(),
    school_year: Number(state.cfgYear) || new Date().getFullYear(),
    default_course: state.cfgDefaultCourse.trim(),
    s1_start: state.cfgS1Start.trim(),
    s1_end: state.cfgS1End.trim(),
    s2_start: state.cfgS2Start.trim(),
    s2_end: state.cfgS2End.trim(),
    inactivity_minutes: Number(state.cfgInactivityMin) || 0,
  });
  if (res) {
    state.activeModal = null;
    state.customSimulation = null;
    syncDash(res);
    if (state.cfgDefaultCourse.trim()) {
      state.syncCourse = state.cfgDefaultCourse.trim();
    }
    const d = defaultDatesForPeriod(state.syncPeriod, state.syncCutoff);
    state.syncStartDate = d.start;
    setToast("Configuración institucional y calendario guardados.", "ok");
  }
  render();
}

async function handleRunAttSim(): Promise<void> {
  const tgt = Math.max(1, Math.min(100, Number(state.simTargetPct) || 85));
  const remRaw = state.simRemainingDays.trim();
  const res = await callServer<{ simulation?: AttendanceSimulation }>("simulate_attendance_projection", {
    target_pct: tgt,
    remaining_days: remRaw === "" ? null : Math.max(0, Math.round(Number(remRaw) || 0)),
    s2_end: state.cfgS2End.trim(),
  });
  if (res?.simulation) {
    state.customSimulation = res.simulation;
    setToast(`Simulación proyectada al ${tgt}% recalculada.`, "ok");
  }
  render();
}

async function handleSuggestRecognitions(): Promise<void> {
  const res = await callServer<
    DashboardPayload & { recognitions_result?: { progress_blocked?: boolean; progress_blocked_reason?: string } }
  >("suggest_recognitions", {
    baseline_snapshot_id: state.recogBaselineId ? Number(state.recogBaselineId) : null,
  });
  if (res) {
    state.recogSuggestedResult = res.recognitions_result || null;
    syncDash(res);
    if (res.recognitions_result?.progress_blocked) {
      setToast(res.recognitions_result.progress_blocked_reason || "Progreso bloqueado entre cortes incompatibles.", "info");
    } else {
      setToast("Sugerencias de reconocimiento actualizadas con empates completos.", "ok");
    }
  }
  render();
}

async function handleSaveRecognition(): Promise<void> {
  const ped = state.dash?.pedagogical;
  const rows = ped?.heatmap_rows || [];
  const chosen = rows.find((r) => r.student_key === state.recogStudentKey) || rows[0];
  if (!chosen || !state.recogBasis.trim()) {
    setToast("Selecciona un estudiante y describe el fundamento del reconocimiento.", "error");
    render();
    return;
  }
  const res = await callServer<DashboardPayload>("save_student_recognition", {
    student_key: chosen.student_key,
    student_name: chosen.name,
    course_name: state.dash?.report?.course || "",
    category: state.recogCat || "seleccion_docente",
    basis_summary: state.recogBasis.trim(),
    note: state.recogNote.trim(),
  });
  if (res) {
    state.recogBasis = "";
    state.recogNote = "";
    syncDash(res);
    setToast("Reconocimiento docente registrado en historial.", "ok");
  }
  render();
}

async function handleUpdateRecognitionStatus(
  recognitionId: number,
  status: "confirmed" | "dismissed" | "suggested"
): Promise<void> {
  const res = await callServer<DashboardPayload>("update_recognition_status", {
    recognition_id: recognitionId,
    status,
  });
  if (res) {
    syncDash(res);
    setToast(`Reconocimiento #${recognitionId} actualizado.`, "ok");
  }
  render();
}

async function handleSaveCourseGoal(): Promise<void> {
  if (!state.goalTitle.trim()) {
    setToast("Ingresa un título para la meta o actividad de orientación.", "error");
    render();
    return;
  }
  const res = await callServer<DashboardPayload>("save_course_goal", {
    title: state.goalTitle.trim(),
    course_name: state.dash?.report?.course || "",
    category: state.goalCat || "meta_colectiva",
    target_description: state.goalTarget.trim(),
    activity_plan: state.goalPlan.trim(),
    next_review_date: state.goalDue.trim(),
  });
  if (res) {
    state.goalTitle = "";
    state.goalTarget = "";
    state.goalPlan = "";
    state.goalDue = "";
    syncDash(res);
    setToast("Meta colectiva / plan de orientación guardado.", "ok");
  }
  render();
}

async function handleUpdateCourseGoal(goalId: number, status: string): Promise<void> {
  const res = await callServer<DashboardPayload>("update_course_goal", {
    goal_id: goalId,
    status,
  });
  if (res) {
    syncDash(res);
    setToast(`Meta #${goalId} actualizada.`, "ok");
  }
  render();
}

async function handleSaveDraft(): Promise<void> {
  if (!state.draft) return;
  const res = await callServer<DashboardPayload>("save_jefatura_draft", {
    report: state.draft,
    out_dir: state.outDirDraft || "",
  });
  if (res) {
    state.dirty = false;
    syncDash(res);
    setToast("Cambios guardados conservando el corte oficial y advertencias.", "ok");
  }
  render();
}

async function openPreExportReview(): Promise<void> {
  if (state.dirty && state.draft) {
    const saved = await callServer<DashboardPayload>("save_jefatura_draft", {
      report: state.draft,
      out_dir: state.outDirDraft || "",
    });
    if (!saved) return;
    state.dirty = false;
    syncDash(saved);
  }
  state.openPopover = null;
  state.allowCriticalExport = false;
  state.anonymousExport = state.privacyMode === "anonimo";
  state.activeModal = "pre_export";
  render();
}

async function handleGeneratePpts(allowCritical = false, anonymous = false): Promise<void> {
  if (state.dirty && state.draft) {
    const saved = await callServer<DashboardPayload>("save_jefatura_draft", {
      report: state.draft,
      out_dir: state.outDirDraft || "",
    });
    if (!saved) return;
    state.dirty = false;
    syncDash(saved);
  }
  const res = await callServer<DashboardPayload>("generate_jefatura_ppts", {
    out_dir: state.outDirDraft || "",
    create_subfolder: true,
    allow_critical: allowCritical,
    anonymous,
  });
  if (res) {
    syncDash(res);
    state.tab = "salidas";
    state.openPopover = null;
    state.activeModal = null;
    setToast(`PowerPoint generados en ${res.target_dir || res.out_dir}`, "ok");
  }
  render();
}

async function handleGenerateTraspasoDocx(allowCritical = false): Promise<void> {
  if (state.projectorMode) {
    setToast("El documento Traspaso .docx contiene nóminas nominales; vuelve a modo Privado para generarlo.", "info");
    render();
    return;
  }
  if (state.dirty && state.draft) {
    const saved = await callServer<DashboardPayload>("save_jefatura_draft", {
      report: state.draft,
      out_dir: state.outDirDraft || "",
    });
    if (!saved) return;
    state.dirty = false;
    syncDash(saved);
  }
  const rd = state.dash?.export_readiness;
  if (rd?.has_blocking) {
    setToast("Completa las validaciones obligatorias antes de generar el Traspaso: " + rd.blocking.join(" | "), "error");
    render();
    return;
  }
  if (rd?.unoverridable_critical) {
    setToast("Exportación bloqueada por discrepancia crítica de curso, año o período.", "error");
    render();
    return;
  }
  const res = await callServer<
    DashboardPayload & {
      traspaso_result?: {
        output_path?: string;
        filename?: string;
        filled_sections?: string[];
        blank_sections?: string[];
      };
    }
  >("generate_traspaso_docx", {
    out_dir: state.outDirDraft || "",
    template_path: state.traspasoTemplateDraft.trim(),
    create_subfolder: true,
    allow_critical: allowCritical,
  });
  if (res) {
    state.traspasoResult = res.traspaso_result || null;
    syncDash(res);
    state.tab = "salidas";
    setToast(`Traspaso Word (.docx) generado en ${res.target_dir || res.out_dir}`, "ok");
  }
  render();
}

async function handleParseJsonText(rawText: string): Promise<void> {
  try {
    const parsed = JSON.parse(rawText.replace(/^\uFEFF/, ""));
    const res = await callServer<DashboardPayload>("save_jefatura_draft", {
      report: parsed,
      out_dir: state.outDirDraft || "",
    });
    if (res) {
      state.dirty = false;
      state.openPopover = null;
      state.jsonPasteDraft = "";
      syncDash(res);
      setToast("JSON validado y cargado en Centro Jefatura.", "ok");
    }
  } catch (err) {
    setToast("JSON inválido: " + (err instanceof Error ? err.message : String(err)), "error");
  }
  render();
}

async function sendPromptToChat(text: string): Promise<void> {
  if (!state.caps.message) {
    setToast("La extracción por navegador IA está disponible desde el chat de Antigravity.", "info");
    render();
    return;
  }
  try {
    await app.sendMessage({ role: "user", content: [{ type: "text", text }] });
    setToast("Solicitud enviada al chat para sincronizar desde Lirmi (solo lectura).", "ok");
  } catch (err) {
    setToast(err instanceof Error ? err.message : String(err), "error");
  }
  render();
}

async function attachOutputContext(): Promise<void> {
  const files = state.dash?.existing_files || [];
  if (!state.caps.updateModelContext || !files.length) return;
  try {
    const latest = files.slice(0, 2);
    await app.updateModelContext({
      content: latest.map((f) => ({
        type: "text",
        text: `Presentación de jefatura (${f.audience || "Informe"}): ${f.path}`,
        _meta: { "com.google.antigravity/ui": { label: f.filename || f.name } },
      })),
    });
    setToast("Rutas adjuntadas al contexto del próximo mensaje.", "ok");
  } catch (err) {
    setToast(err instanceof Error ? err.message : String(err), "error");
  }
  render();
}

function renderGaugeSvg(grade: number | null): string {
  const pct = grade === null ? 0 : Math.max(0, Math.min(1, (grade - 1) / 6));
  const radius = 64;
  const arcLen = Math.PI * radius;
  const dash = (pct * arcLen).toFixed(1);
  const color = grade === null ? "var(--fp-line)" : grade >= 5.5 ? "var(--fp-success)" : grade >= 4.0 ? "var(--fp-gold)" : "var(--fp-coral)";
  return `
    <svg class="fp-gauge-svg" viewBox="0 0 160 96" aria-hidden="true">
      <path d="M 16 82 A 64 64 0 0 1 144 82" fill="none" stroke="var(--fp-surface-muted)" stroke-width="14" stroke-linecap="round"/>
      <path d="M 16 82 A 64 64 0 0 1 144 82" fill="none" stroke="${color}" stroke-width="14" stroke-linecap="round" stroke-dasharray="${dash} ${arcLen.toFixed(1)}"/>
      <text x="80" y="68" text-anchor="middle" class="fp-svg-hero">${esc(fmtNum(grade))}</text>
      <text x="80" y="86" text-anchor="middle" class="fp-svg-sub">Escala 1,0 – 7,0</text>
    </svg>`;
}

function renderCourseSelectOptions(): string {
  const catalog = state.dash?.courses_catalog || [];
  const hasCurrent = state.syncCourse ? catalog.some((c) => c.name === state.syncCourse) : false;
  const opts: string[] = [
    `<option value="" ${!state.syncCourse ? "selected" : ""}>-- Selecciona un curso --</option>`,
    ...catalog.map(
      (c) => `<option value="${esc(c.name)}" ${c.name === state.syncCourse ? "selected" : ""}>${esc(c.name)}</option>`
    ),
  ];
  if (state.syncCourse && !hasCurrent) {
    opts.splice(1, 0, `<option value="${esc(state.syncCourse)}" selected>${esc(state.syncCourse)}</option>`);
  }
  return opts.join("");
}

function renderPeriodOptions(selected: string): string {
  const yr = activeSchoolYear();
  const options = [`Primer semestre ${yr}`, `Segundo semestre ${yr}`, `Año completo ${yr}`];
  if (selected && !options.includes(selected)) {
    options.unshift(selected);
  }
  return options
    .map((p) => `<option value="${esc(p)}" ${selected === p ? "selected" : ""}>${esc(p)}</option>`)
    .join("");
}

function renderKindBadge(kind: string, label?: string): string {
  if (kind === "positive") return `<span class="fp-badge fp-badge-pos">${esc(label || "Positiva")}</span>`;
  if (kind === "negative") return `<span class="fp-badge fp-badge-neg">${esc(label || "Negativa")}</span>`;
  if (kind === "interviews") return `<span class="fp-badge fp-badge-ent">${esc(label || "Entrevista")}</span>`;
  return `<span class="fp-badge fp-badge-obs">${esc(label || "Observación")}</span>`;
}

function renderOnboarding(): string {
  const canMsg = Boolean(state.caps.message);
  return `
    <section class="fp-panel fp-onboard">
      <div class="fp-onboard-head">
        ${SHIELD_SVG}
        <div>
          <h2 class="fp-panel-title" style="margin-bottom:3px">Bienvenido al Centro Jefatura · Colegio Santa María</h2>
          <p class="fp-sub" style="margin:0">Analiza 1° Semestre, 2° Semestre o Año completo desde Lirmi: notas, asistencia real vs con licencias médicas y justificaciones, anotaciones, atrasos y riesgo de repitencia.</p>
        </div>
      </div>

      <div class="fp-meta-grid">
        <label class="fp-field">
          <span>Curso de jefatura</span>
          <select id="selOnboardCourse" class="fp-select">${renderCourseSelectOptions()}</select>
        </label>
        <label class="fp-field">
          <span>Período</span>
          <select id="selOnboardPeriod" class="fp-select">${renderPeriodOptions(state.syncPeriod)}</select>
        </label>
        <label class="fp-field">
          <span>Fecha inicio</span>
          <input id="inpOnboardStart" class="fp-input" value="${esc(state.syncStartDate)}" />
        </label>
        <label class="fp-field">
          <span>Fecha de corte</span>
          <input id="inpOnboardCutoff" class="fp-input" value="${esc(state.syncCutoff)}" />
        </label>
      </div>

      <div class="fp-onboard-grid">
        <button type="button" id="btnOnboardChrome" class="fp-action-card" ${state.busy ? "disabled" : ""}>
          <div class="fp-action-title">${ICONS.globe} 1. Abrir Chrome Lirmi</div>
          <div class="fp-sub">Abre la ventana dedicada de Lirmi (solo lectura) para iniciar sesión una vez o reutilizar tu sesión abierta.</div>
        </button>
        <button type="button" id="btnOnboardFastSync" class="fp-action-card" ${state.busy ? "disabled" : ""}>
          <div class="fp-action-title">${ICONS.refresh} 2. Sincronizar rápido (CDP)</div>
          <div class="fp-sub">Descarga en paralelo notas, asistencia, detalle de inasistencias/licencias, anotaciones, atrasos y riesgo de repitencia.</div>
        </button>
        ${
          canMsg
            ? `<button type="button" id="btnOnboardLirmi" class="fp-action-card">
                <div class="fp-action-title">${ICONS.sparkles} Sincronizar vía Navegador IA</div>
                <div class="fp-sub">Usa el subagente browser de Antigravity para extraer el resumen del curso en solo lectura.</div>
              </button>`
            : ""
        }
        <button type="button" id="btnOnboardFolder" class="fp-action-card">
          <div class="fp-action-title">${ICONS.folder} Reprocesar carpeta de exportaciones</div>
          <div class="fp-sub">Lee archivos .xls / .xlsx / .csv descargados manualmente desde Lirmi.</div>
        </button>
        <label class="fp-action-card" for="inpOnboardFile">
          <div class="fp-action-title">${ICONS.upload} Cargar archivo JSON conciliado</div>
          <div class="fp-sub">Selecciona un JSON local ya validado sin subir datos a la nube.</div>
          <input id="inpOnboardFile" type="file" accept=".json,application/json" style="display:none" />
        </label>
        <button type="button" id="btnOnboardDemo" class="fp-action-card">
          <div class="fp-action-title">${ICONS.sparkles} Probar con ejemplo ficticio</div>
          <div class="fp-sub">Carga 13 estudiantes ficticios (con empate en el 10° lugar) para explorar el diseño.</div>
        </button>
      </div>
      ${
        (state.dash?.history_snapshots?.length || 0) > 0
          ? `<div class="fp-divider"></div>
             <div class="fp-stack">
               <div class="fp-stat-lbl">Cortes guardados en historial SQLite (${state.dash?.history_snapshots?.length})</div>
               <div class="fp-pill-row">
                 ${(state.dash?.history_snapshots || [])
                   .slice(0, 6)
                   .map(
                     (h) =>
                       `<button type="button" class="fp-btn" data-load-snapshot="${h.id}">${esc(h.course)} · ${esc(h.period)} · ${esc(h.cutoff)}</button>`
                   )
                   .join("")}
               </div>
             </div>`
          : ""
      }
    </section>
  `;
}

function renderSummaryStrip(rep: ReportData, st: StatsData, details: DetailsPayload | null | undefined): string {
  const pos = rep.positive ?? 0;
  const neg = rep.negative ?? 0;
  const anotLabel = rep.positive === null && rep.negative === null ? "Sin dato" : `+${fmtNum(rep.positive, 0)} / -${fmtNum(rep.negative, 0)}`;
  const tardies = details?.tardies_summary;
  const riskCount = details?.risk_students?.length ?? null;
  const withdrawn = details?.withdrawn_count ?? 0;
  const attSum = details?.attendance_summary;

  return `
    <section class="fp-summary-strip" aria-label="Indicadores principales del curso">
      <div class="fp-stat-hero">
        <div class="fp-stat-lbl">Promedio general oficial</div>
        <div class="fp-stat-hero-row">
          <span class="fp-stat-hero-val">${esc(fmtNum(rep.classGrade))}</span>
          <span class="fp-pill fp-pill-navy">${esc(rep.course)}</span>
          ${state.dash?.is_demo ? `<span class="fp-pill fp-pill-gold">Demo ficticio</span>` : ""}
        </div>
        <div class="fp-stat-sub">${esc(rep.period)} · ${details?.start_date ? `Desde ${esc(details.start_date)} · ` : ""}Corte ${esc(rep.cutoff)}</div>
      </div>
      <div class="fp-stat-rail-4">
        <button type="button" class="fp-stat-cell fp-stat-btn" data-go-tab="asistencia">
          <span class="fp-stat-lbl">Asistencia oficial</span>
          <span class="fp-stat-val">${rep.classAttendance === null ? "Sin dato" : esc(fmtNum(rep.classAttendance)) + " %"}</span>
          <span class="fp-stat-sub">${attSum ? `+Justif: ${fmtNum(attSum.pct_with_justified, 1)}%` : `${st.with_attendance}/${st.total_students} con registro`}</span>
        </button>
        <button type="button" class="fp-stat-cell fp-stat-btn" data-go-tab="anotaciones">
          <span class="fp-stat-lbl">Anotaciones</span>
          <span class="fp-stat-val">${esc(anotLabel)}</span>
          <span class="fp-stat-sub">${
            details?.annotations_summary
              ? `${details.annotations_summary.observations ?? 0} obs · ${details.annotations_summary.interviews ?? 0} entr`
              : `${pos + neg} registradas`
          }</span>
        </button>
        <button type="button" class="fp-stat-cell fp-stat-btn" data-go-tab="atrasos">
          <span class="fp-stat-lbl">Atrasos</span>
          <span class="fp-stat-val">${tardies ? esc(fmtNum(tardies.total_tardies, 0)) : "—"}</span>
          <span class="fp-stat-sub">${tardies?.accumulated_time ? esc(tardies.accumulated_time) : "Sin sincronizar"}</span>
        </button>
        <button type="button" class="fp-stat-cell fp-stat-btn" data-go-tab="estudiantes">
          <span class="fp-stat-lbl">Matrícula / Riesgo</span>
          <span class="fp-stat-val">${st.total_students}${riskCount !== null ? ` · ${riskCount} alerta` : ""}</span>
          <span class="fp-stat-sub">${withdrawn ? `${withdrawn} retirados excl.` : `${st.slides_count} diapos PPTX`}</span>
        </button>
      </div>
    </section>
  `;
}

function renderSyncMetaBanner(): string {
  const dash = state.dash;
  const meta = dash?.sync_meta;
  const reconcil = dash?.details?.reconciliation;
  const src = meta?.sources_detected;
  const warns = meta?.warnings || [];
  const failed = meta?.failed_sources || [];
  const hasEdits = Boolean(dash?.has_manual_edits);
  const diffs = dash?.draft_diffs || [];
  const isStale = Boolean(dash?.details_stale);
  const hasBackup = Boolean(dash?.has_backup);

  if (!src && !warns.length && !hasEdits && !isStale && !reconcil) return "";

  return `
    <div class="fp-stack">
      ${
        hasEdits || isStale
          ? `<section class="fp-diff-box">
              <div class="fp-chart-head">
                <div>
                  <strong>${hasEdits ? "Borrador editado respecto al corte oficial" : "Corte conciliado"}</strong>
                  ${isStale ? ` · <span class="fp-pct-low">Nómina modificada: detalles individuales pueden no coincidir</span>` : ""}
                </div>
                <div class="fp-controls">
                  ${hasEdits ? `<button type="button" id="btnRestoreOfficial" class="fp-btn fp-btn-ghost">Restaurar original</button>` : ""}
                </div>
              </div>
              ${diffs.length ? `<div class="fp-sub" style="margin-top:4px">${diffs.map((d) => esc(d)).join(" · ")}</div>` : ""}
            </section>`
          : ""
      }
      ${
        src || warns.length || failed.length || hasBackup
          ? `<section class="${meta?.is_partial || failed.length ? "fp-warn-critical" : "fp-warn-banner"}">
              <div class="fp-chart-head">
                <div>
                  <strong>Fuente Lirmi:</strong>
                  ${src ? `${src.files_scanned} archivo(s) · Notas: ${esc(src.grades_file || "Sin fuente")} · Asist: ${esc(src.attendance_file || "Sin fuente")} · Inasist: ${esc(src.absences_file || "Sin fuente")} · Anot: ${esc(src.annotations_file || "Sin fuente")} · Atrasos: ${esc(src.tardies_file || "Sin fuente")} · Riesgo: ${esc(src.risk_file || "Sin fuente")}` : ""}
                </div>
                <div class="fp-controls">
                  ${failed.length ? `<button type="button" id="btnRetryFailedSources" class="fp-btn fp-btn-ghost">Reintentar pendientes (${failed.length})</button>` : ""}
                  ${reconcil ? `<button type="button" id="btnToggleReconcil" class="fp-btn fp-btn-ghost">${state.showReconcil ? "Ocultar cobertura" : "Ver cobertura"}</button>` : ""}
                  ${hasBackup ? `<button type="button" id="btnRestoreBackup" class="fp-btn fp-btn-ghost">Volver al corte anterior</button>` : ""}
                </div>
              </div>
              ${warns.length ? `<ul>${warns.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
              ${(() => {
                const refs = dash?.active_jefatura?.dimension_references;
                if (!refs || (!meta?.is_partial && refs.latest_integral)) return "";
                const li = refs.latest_integral;
                const d = refs.dimensions || {};
                const fmtD = (lbl: string, x: DimensionRefItem | null | undefined) =>
                  `${lbl}: ${x ? `${esc(x.cutoff)} (#${x.snapshot_id})` : "Sin referencia"}`;
                return `<div class="fp-sub" style="margin-top:6px"><strong>Referencias válidas por dimensión:</strong> Último corte integral: ${li ? `${esc(li.cutoff)} (#${li.id})` : "Ninguno"} · ${fmtD("Notas", d.grades)} · ${fmtD("Asistencia", d.attendance)} · ${fmtD("Anotaciones", d.annotations)} · ${fmtD("Atrasos", d.tardies)}</div>`;
              })()}
              ${
                state.showReconcil && reconcil
                  ? `<div class="fp-table-wrap" style="margin-top:8px;max-height:240px">
                      <table class="fp-table">
                        <thead>
                          <tr>
                            <th>Fuente</th>
                            <th>Estado</th>
                            <th class="fp-right">Filas</th>
                            <th class="fp-right">Únicos</th>
                            <th class="fp-right">Cruce</th>
                            <th class="fp-right">Sin cruce</th>
                            <th class="fp-right">Dupl./Ambig.</th>
                          </tr>
                        </thead>
                        <tbody>
                          ${reconcil.sources
                            .map((s) => {
                              const stBadge =
                                s.status === "ok"
                                  ? `<span class="fp-badge fp-badge-pos">Verificada</span>`
                                  : s.status === "missing"
                                  ? `<span class="fp-badge fp-badge-miss">Sin fuente</span>`
                                  : `<span class="fp-badge fp-badge-amb">${esc(s.status)}</span>`;
                              const dupsCount = s.duplicates.length + s.ambiguities.length;
                              return `
                                <tr>
                                  <td><strong>${esc(s.label)}</strong></td>
                                  <td>${stBadge}</td>
                                  <td class="fp-right fp-num">${s.rows_read}</td>
                                  <td class="fp-right fp-num">${s.unique_students}</td>
                                  <td class="fp-right fp-num">${s.matched}</td>
                                  <td class="fp-right fp-num">${s.unmatched_base.length + s.extra_in_source.length}</td>
                                  <td class="fp-right fp-num">${dupsCount}</td>
                                </tr>`;
                            })
                            .join("")}
                        </tbody>
                      </table>
                    </div>`
                  : ""
              }
            </section>`
          : ""
      }
    </div>
  `;
}

function renderResumen(rep: ReportData, st: StatsData, details: DetailsPayload | null | undefined): string {
  const attPct = rep.classAttendance ?? 0;
  const pos = rep.positive ?? 0;
  const neg = rep.negative ?? 0;
  const totalConv = Math.max(1, pos + neg);
  const posW = rep.positive === null && rep.negative === null ? 0 : Math.round((pos / totalConv) * 100);
  const negW = rep.positive === null && rep.negative === null ? 0 : 100 - posW;

  const gradeCovPct = st.total_students ? Math.round((st.with_grade / st.total_students) * 100) : 0;
  const attCovPct = st.total_students ? Math.round((st.with_attendance / st.total_students) * 100) : 0;
  const annSum = details?.annotations_summary;
  const tardies = details?.tardies_summary;
  const riskCount = details?.risk_students?.length ?? 0;
  const attSum = details?.attendance_summary;

  return `
    ${renderSyncMetaBanner()}
    <div class="fp-dash-grid">
      <article class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Aprendizaje y Asistencia</h2>
          <button type="button" class="fp-chart-link" data-go-tab="asistencia">Ver asistencia</button>
        </div>
        <div class="fp-gauge-wrap">
          ${renderGaugeSvg(rep.classGrade)}
          <div class="fp-dual-bars">
            <div class="fp-h-bar-row">
              <span class="fp-h-bar-lbl" style="width:92px">Oficial</span>
              <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-navy" style="width:${Math.min(100, Math.max(0, attPct))}%"></span></span>
              <span class="fp-h-bar-val">${rep.classAttendance === null ? "—" : esc(fmtNum(rep.classAttendance)) + "%"}</span>
            </div>
            ${
              attSum
                ? `<div class="fp-h-bar-row">
                    <span class="fp-h-bar-lbl" style="width:92px">+ Lic. Méd.</span>
                    <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-ok" style="width:${Math.min(100, attSum.pct_with_medical)}%"></span></span>
                    <span class="fp-h-bar-val">${esc(fmtNum(attSum.pct_with_medical, 1))}%</span>
                  </div>
                  <div class="fp-h-bar-row">
                    <span class="fp-h-bar-lbl" style="width:92px">+ Justificados</span>
                    <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-ok" style="width:${Math.min(100, attSum.pct_with_justified)}%"></span></span>
                    <span class="fp-h-bar-val">${esc(fmtNum(attSum.pct_with_justified, 1))}%</span>
                  </div>`
                : ""
            }
          </div>
        </div>
      </article>

      <article class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Convivencia del Período</h2>
          <button type="button" class="fp-chart-link" data-go-tab="anotaciones">Ver detalle</button>
        </div>
        <div class="fp-conv-numbers">
          <div class="fp-band-box is-ok">
            <div class="fp-band-title">Positivas</div>
            <div class="fp-band-val">${esc(fmtNum(rep.positive, 0))}</div>
          </div>
          <div class="fp-band-box is-bad">
            <div class="fp-band-title">Negativas</div>
            <div class="fp-band-val">${esc(fmtNum(rep.negative, 0))}</div>
          </div>
        </div>
        <div class="fp-progress-track" style="height:10px">
          <div class="fp-progress-ok" style="width:${posW}%"></div>
          <div class="fp-progress-bad" style="width:${negW}%"></div>
        </div>
        <div class="fp-pill-row">
          ${annSum ? `<span class="fp-pill fp-pill-navy">Observaciones: ${annSum.observations ?? 0}</span><span class="fp-pill fp-pill-gold">Entrevistas: ${annSum.interviews ?? 0}</span>` : `<span class="fp-sub">En el PPTX solo se incluyen totales grupales.</span>`}
        </div>
      </article>

      <article class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Atrasos y Alertas de Repitencia</h2>
          <button type="button" class="fp-chart-link" data-go-tab="atrasos">Ver detalle</button>
        </div>
        ${
          tardies || details?.risk_students
            ? `<div class="fp-conv-numbers">
                <div class="fp-band-box">
                  <div class="fp-band-title">Total atrasos</div>
                  <div class="fp-band-val">${esc(fmtNum(tardies?.total_tardies ?? 0, 0))}</div>
                  <div class="fp-sub">${esc(tardies?.accumulated_time || "—")}</div>
                </div>
                <div class="fp-band-box ${riskCount > 0 ? "is-bad" : "is-ok"}">
                  <div class="fp-band-title">Riesgo repitencia</div>
                  <div class="fp-band-val">${riskCount}</div>
                  <div class="fp-sub">${tardies?.students_tardy ? `Atrasados: ${esc(tardies.students_tardy)}` : "Estudiantes en alerta"}</div>
                </div>
              </div>`
            : `<p class="fp-sub" style="margin:0">Usa <strong>Sincronizar rápido (CDP)</strong> para cargar atrasos, riesgo de repitencia, notas por asignatura y justificaciones.</p>`
        }
        <div class="fp-dual-bars">
          <div class="fp-h-bar-row">
            <span class="fp-h-bar-lbl" style="width:76px">Con notas</span>
            <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-navy" style="width:${gradeCovPct}%"></span></span>
            <span class="fp-h-bar-val" style="width:54px">${st.with_grade}/${st.total_students}</span>
          </div>
          <div class="fp-h-bar-row">
            <span class="fp-h-bar-lbl" style="width:76px">Con asist.</span>
            <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-ok" style="width:${attCovPct}%"></span></span>
            <span class="fp-h-bar-val" style="width:54px">${st.with_attendance}/${st.total_students}</span>
          </div>
        </div>
      </article>

      <article class="fp-panel fp-chart-card">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Mapa de Diapositivas (${st.slides_count} por PPTX)</h2>
          <button type="button" class="fp-chart-link" data-go-tab="salidas">Ir a salidas</button>
        </div>
        <ol class="fp-slide-map">
          <li><strong>Oración inicial</strong> · Escudo y acuarela de la Virgen María</li>
          <li><strong>Aprendizaje y asistencia</strong> · Promedio ${esc(fmtNum(rep.classGrade))} y asistencia ${rep.classAttendance === null ? "Sin dato" : esc(fmtNum(rep.classAttendance)) + " %"}</li>
          <li><strong>Anotaciones del período</strong> · Reconocimientos y acuerdos</li>
          <li><strong>Primeros lugares en notas</strong> · ${Math.max(1, Math.ceil(st.top_grade.length / 8))} diapo(s)</li>
          <li><strong>Primeros lugares en asistencia</strong> · ${Math.max(1, Math.ceil(st.top_attendance.length / 8))} diapo(s)</li>
          <li><strong>Cierre por audiencia</strong> · Cobertura (Interno) / Acompañamiento (Apoderados)</li>
        </ol>
      </article>
    </div>
  `;
}

function renderAttendanceSimulatorSection(dash: DashboardPayload | null): string {
  const sim = state.customSimulation || dash?.attendance_simulation;
  if (!sim || !sim.has_snapshot) return "";
  const simStatusBadge = (st: string): string => {
    if (st === "asegurada") return `<span class="fp-badge fp-badge-pos">✓ Asegurada</span>`;
    if (st === "alcanzable") return `<span class="fp-badge fp-badge-obs">◐ Alcanzable</span>`;
    if (st === "inalcanzable") return `<span class="fp-badge fp-badge-neg">! Inalcanzable</span>`;
    return `<span class="fp-badge fp-badge-miss">— Sin base</span>`;
  };
  return `
    <section class="fp-panel fp-stack" id="panelAttSimulator" style="border-color:var(--fp-ink)">
      <div class="fp-chart-head">
        <div>
          <h2 class="fp-panel-title" style="margin:0">Simulador de Proyección de Asistencia (No oficial)</h2>
          <div class="fp-sub">Corte efectivo: <strong>${esc(sim.cutoff || "—")}</strong> · Cierre escolar: <strong>${esc(sim.s2_end || state.cfgS2End)}</strong> · Días hábiles proyectados restantes: <strong>${sim.remaining_days ?? 0}</strong> <span class="fp-badge fp-badge-obs">${sim.remaining_origin === "manual" ? "Manual" : "Calendario L-V inferido"}</span></div>
        </div>
        <div class="fp-toolbar" style="flex-wrap:wrap">
          <label class="fp-sub">Meta % <input id="inpSimTargetPct" type="number" min="1" max="100" step="1" class="fp-input-sm" value="${esc(state.simTargetPct)}" /></label>
          <label class="fp-sub">Días rest. (opcional) <input id="inpSimRemainingDays" type="number" min="0" max="200" class="fp-input-sm" placeholder="Auto" value="${esc(state.simRemainingDays)}" /></label>
          <button type="button" id="btnRunAttSim" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Simular proyección</button>
        </div>
      </div>
      <div class="fp-warn-banner">${esc(sim.disclaimer)}</div>
      ${
        state.projectorMode
          ? `<div class="fp-muted">Modo ${state.privacyMode === "anonimo" ? "Anónimo" : "Reunión"} activo: la nómina individual del simulador está oculta.</div>`
          : `<div class="fp-table-wrap">
              <table class="fp-table">
                <thead>
                  <tr>
                    <th>Estudiante</th>
                    <th class="fp-right">% Oficial</th>
                    <th class="fp-right">Asist. / D.T.</th>
                    <th>Origen base</th>
                    <th class="fp-right">% Máx. alc.</th>
                    <th class="fp-right">Días req. (≥0)</th>
                    <th>Estado referencial</th>
                  </tr>
                </thead>
                <tbody>
                  ${sim.rows
                    .map(
                      (r) => `
                        <tr>
                          <td><strong>${esc(r.name)}</strong></td>
                          <td class="fp-right fp-num">${r.official_attendance === null ? `<span class="fp-muted">Sin dato</span>` : `${esc(fmtNum(r.official_attendance, 1))}%`}</td>
                          <td class="fp-right fp-num">${r.working_days && r.attended_days !== null ? `${r.attended_days} / ${r.working_days}` : `<span class="fp-muted">—</span>`}</td>
                          <td>${
                            r.days_origin === "reconstructed_from_pct_and_absences"
                              ? `<span class="fp-badge fp-badge-obs">Reconstruida (% e inasist.)</span>`
                              : `<span class="fp-badge fp-badge-miss">Sin base</span>`
                          }</td>
                          <td class="fp-right fp-num">${r.max_reachable_pct === null ? "—" : `${esc(fmtNum(r.max_reachable_pct, 1))}%`}</td>
                          <td class="fp-right fp-num">${r.needed_days === null ? "—" : r.needed_days}</td>
                          <td>${simStatusBadge(r.sim_status)} <span class="fp-sub">${esc(r.sim_label)}</span></td>
                        </tr>`
                    )
                    .join("")}
                </tbody>
              </table>
            </div>`
      }
    </section>`;
}

function renderAsistenciaTab(rep: ReportData, details: DetailsPayload | null | undefined, dash: DashboardPayload | null): string {
  const attSum = details?.attendance_summary;
  const students = details?.students_detail || [];
  if (!attSum) {
    return `
      <div class="fp-stack">
        <section class="fp-panel fp-stack">
          <h2 class="fp-panel-title" style="margin:0">Análisis de Asistencia, Licencias Médicas y Días Justificados</h2>
          <p class="fp-sub" style="margin:0">Para calcular los porcentajes contando licencias médicas y días justificados, presiona <strong>Sincronizar rápido</strong> (descarga automáticamente el <em>Detalle de inasistencias</em> de Lirmi junto con la asistencia oficial del período seleccionado).</p>
        </section>
        ${renderAttendanceSimulatorSection(dash)}
      </div>
    `;
  }

  const q = state.attSearch.trim().toLowerCase();
  const filtered = students.filter((s) => {
    if (q && !s.name.toLowerCase().includes(q)) return false;
    if (state.attFilter === "med" && (s.medical_leaves || 0) <= 0) return false;
    if (state.attFilter === "just" && (s.justified_days || 0) <= 0) return false;
    if (state.attFilter === "low85" && (s.attendance === null || s.attendance >= 85)) return false;
    if (
      state.attFilter === "rescued85" &&
      !(s.attendance !== null && s.attendance < 85 && (s.attendance_with_justified ?? 0) >= 85)
    ) {
      return false;
    }
    return true;
  });

  const absRecs = attSum.absence_records.filter((r) => !q || r.student.toLowerCase().includes(q) || r.motivo.toLowerCase().includes(q));
  const maxMot = Math.max(1, ...attSum.motives_breakdown.map((m) => m.count));

  return `
    <div class="fp-stack">
      <section class="fp-kpi-4">
        <article class="fp-panel">
          <div class="fp-stat-lbl">Asistencia oficial (real)</div>
          <div class="fp-stat-hero-val" style="margin:4px 0">${esc(fmtNum(attSum.pct_official, 1))}%</div>
          <div class="fp-stat-sub">${attSum.total_attended_days} asist. / ${attSum.total_student_days} días-est. · Base ${attSum.class_working_days ?? "—"} D.T.</div>
        </article>
        <article class="fp-panel" style="border-color:var(--fp-success)">
          <div class="fp-stat-lbl">Contando licencias médicas</div>
          <div class="fp-stat-hero-val fp-pct-up" style="margin:4px 0">${esc(fmtNum(attSum.pct_with_medical, 1))}%</div>
          <div class="fp-stat-sub">+${esc(fmtNum(attSum.gain_medical, 1))} pts · ${attSum.total_medical_leaves} días con licencia médica</div>
        </article>
        <article class="fp-panel" style="border-color:var(--fp-ink)">
          <div class="fp-stat-lbl">Contando todos los justificados</div>
          <div class="fp-stat-hero-val" style="margin:4px 0">${esc(fmtNum(attSum.pct_with_justified, 1))}%</div>
          <div class="fp-stat-sub">+${esc(fmtNum(attSum.gain_justified, 1))} pts · ${attSum.total_justified} días justificados totales</div>
        </article>
        <article class="fp-panel">
          <div class="fp-stat-lbl">Inasistencias sin justificar</div>
          <div class="fp-stat-hero-val fp-pct-low" style="margin:4px 0">${attSum.total_unjustified}</div>
          <div class="fp-stat-sub">De ${attSum.total_absences} inasistencias totales (${rep.period})</div>
        </article>
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Desglose de Inasistencias por Motivo</h2>
          <span class="fp-pill fp-pill-navy">${attSum.total_absences} días ausentes en total</span>
        </div>
        <div class="fp-dual-bars">
          ${attSum.motives_breakdown
            .map((m) => {
              const w = Math.round((m.count / maxMot) * 100);
              const isUnjust = m.motivo.toLowerCase().includes("sin justificar");
              const isLic = m.motivo.toLowerCase().includes("licencia");
              return `
                <div class="fp-h-bar-row">
                  <span class="fp-h-bar-lbl" style="width:210px">${esc(m.motivo)}</span>
                  <span class="fp-h-bar-track"><span class="fp-h-bar-fill ${isLic ? "is-ok" : isUnjust ? "" : "is-navy"}" style="width:${w}%;${isUnjust ? "background:var(--fp-coral)" : ""}"></span></span>
                  <span class="fp-h-bar-val" style="width:70px">${m.count} d</span>
                </div>`;
            })
            .join("")}
        </div>
      </section>

      ${
        state.projectorMode
          ? `<section class="fp-panel fp-sub">Modo Proyector activo: las tablas y registros individuales permanecen ocultos en pantalla.</section>`
          : `<section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Simulación por Estudiante: Real vs Licencias Médicas vs Todos los Justificados (${filtered.length}/${students.length})</h2>
            <div class="fp-sub">Calculado sobre días trabajados reales (D.T. base ${attSum.class_working_days ?? "—"}). Útil para evaluar repitencia por asistencia (&lt;85%).</div>
          </div>
        </div>

        <div class="fp-toolbar">
          <input id="inpSearchAtt" class="fp-input" value="${esc(state.attSearch)}" placeholder="Buscar estudiante o motivo..." />
          <div class="fp-filter-pills">
            ${(
              [
                ["all", "Todos"],
                ["med", "Con licencias"],
                ["just", "Con justificados"],
                ["low85", "Oficial <85%"],
                ["rescued85", "Sube a ≥85% justif."],
              ] as [typeof state.attFilter, string][]
            )
              .map(
                ([k, lbl]) =>
                  `<button type="button" class="fp-tab ${state.attFilter === k ? "is-active" : ""}" data-att-filter="${k}">${lbl}</button>`
              )
              .join("")}
          </div>
        </div>

        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th class="fp-center" style="width:42px">N°</th>
                <th>Estudiante</th>
                <th class="fp-right" style="width:58px">D.T.</th>
                <th class="fp-right" style="width:64px">Asist.</th>
                <th class="fp-right" style="width:64px">Inas.</th>
                <th class="fp-right" style="width:72px">Lic. Méd.</th>
                <th class="fp-right" style="width:72px">Just. Tot.</th>
                <th class="fp-right" style="width:82px">% Oficial</th>
                <th class="fp-right" style="width:94px">% + Lic. Méd.</th>
                <th class="fp-right" style="width:92px">% + Justif.</th>
              </tr>
            </thead>
            <tbody>
              ${
                filtered.length
                  ? filtered
                      .map((s) => {
                        const off = s.attendance;
                        const med = s.attendance_with_medical ?? off;
                        const jus = s.attendance_with_justified ?? off;
                        const offLow = off !== null && off < 85;
                        const medUp = off !== null && med !== null && med > off;
                        const jusUp = off !== null && jus !== null && jus > off;
                        return `
                          <tr class="fp-row-clickable" data-open-dossier-key="${esc(s.student_key || "")}" data-open-dossier-name="${esc(s.name)}">
                            <td class="fp-center fp-muted">${s.n_lista ?? "—"}</td>
                            <td><strong>${esc(s.name)}</strong></td>
                            <td class="fp-right fp-num fp-muted">${s.working_days ?? "—"}</td>
                            <td class="fp-right fp-num">${s.attended_days ?? "—"}</td>
                            <td class="fp-right fp-num">${s.absences === null || s.absences === undefined ? `<span class="fp-muted">—</span>` : s.absences}</td>
                            <td class="fp-right fp-num">${s.medical_leaves === null || s.medical_leaves === undefined ? `<span class="fp-muted">—</span>` : s.medical_leaves > 0 ? `<span class="fp-badge fp-badge-pos">${s.medical_leaves}</span>` : `<span class="fp-muted">0</span>`}</td>
                            <td class="fp-right fp-num">${s.justified_days === null || s.justified_days === undefined ? `<span class="fp-muted">—</span>` : s.justified_days > 0 ? `<span class="fp-badge fp-badge-obs">${s.justified_days}</span>` : `<span class="fp-muted">0</span>`}</td>
                            <td class="fp-right fp-num ${offLow ? "fp-pct-low" : ""}">${s.att_status_kind === "ambiguous" ? `<span class="fp-badge fp-badge-amb">Ambiguo</span>` : off === null ? `<span class="fp-muted">${s.att_status_kind === "empty_cell" ? "Vacío" : "Sin dato"}</span>` : esc(fmtNum(off, 0)) + "%"}</td>
                            <td class="fp-right fp-num ${medUp ? "fp-pct-up" : ""}">${med === null ? "—" : esc(fmtNum(med, 1)) + "%"}</td>
                            <td class="fp-right fp-num ${jusUp ? "fp-pct-up" : ""}">${jus === null ? "—" : esc(fmtNum(jus, 1)) + "%"}</td>
                          </tr>`;
                      })
                      .join("")
                  : `<tr><td colspan="10" class="fp-center fp-muted" style="padding:18px">Sin estudiantes en este filtro.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Detalle Diario de Inasistencias y Justificaciones (${absRecs.length})</h2>
          <span class="fp-sub">Filtrado con el buscador superior</span>
        </div>
        <div class="fp-rec-list" style="max-height:320px">
          ${
            absRecs.slice(0, 150).map((r) => {
              const badge =
                r.is_medical_leave === "1"
                  ? `<span class="fp-badge fp-badge-pos">${esc(r.motivo)}</span>`
                  : r.is_justified === "1"
                  ? `<span class="fp-badge fp-badge-obs">${esc(r.motivo)}</span>`
                  : `<span class="fp-badge fp-badge-neg">Sin justificar</span>`;
              return `
                <div class="fp-rec-card">
                  <div class="fp-rec-head">
                    <div>${badge} <strong>${esc(r.student)}</strong></div>
                    <span class="fp-rec-meta">${esc(r.date)}${r.justified_by ? ` · Justificado por: ${esc(r.justified_by)}` : ""}</span>
                  </div>
                </div>`;
            }).join("") || `<div class="fp-muted">Sin inasistencias en el filtro actual.</div>`
          }
          ${absRecs.length > 150 ? `<div class="fp-sub">Mostrando los 150 registros más recientes de ${absRecs.length}. Usa el buscador para filtrar un estudiante específico.</div>` : ""}
        </div>
      </section>`
      }
      ${renderAttendanceSimulatorSection(dash)}
    </div>
  `;
}

function renderEstudiantes(rep: ReportData, details: DetailsPayload | null | undefined): string {
  const list: StudentDetail[] =
    details?.students_detail && details.students_detail.length
      ? details.students_detail
      : rep.students.map((s, i) => ({
          n_lista: i + 1,
          name: s.name,
          grade: s.grade,
          attendance: s.attendance,
          attendance_status: "",
          subjects: {},
          positive: null,
          negative: null,
          observations: null,
          interviews: null,
          annotations_total: null,
          annotations_status: "source_missing",
          tardies: null,
          tardies_justified: null,
          tardies_time: "",
          tardies_status: "source_missing",
          risk_alert: "",
          risk_insufficient: "",
        }));

  const q = state.detailSearch.trim().toLowerCase();
  const filtered = list.filter((s) => {
    if (q && !s.name.toLowerCase().includes(q)) return false;
    if (state.detailFilter === "risk" && !s.risk_alert) return false;
    if (state.detailFilter === "neg" && (s.negative ?? 0) <= 0) return false;
    if (state.detailFilter === "tardy" && (s.tardies ?? 0) <= 0) return false;
    return true;
  });

  const selected = list.find((s) => s.name === state.selectedStudentName) || null;
  const studentRecs = selected
    ? (details?.annotations_records || []).filter((r) => r.student.toLowerCase() === selected.name.toLowerCase())
    : [];

  return `
    <div class="fp-stack">
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Vista Integral de Jefatura por Estudiante (${filtered.length}/${list.length})</h2>
            <div class="fp-sub">Haz clic en cualquier estudiante para ver sus notas por asignatura y su historial de anotaciones.</div>
          </div>
          ${details?.withdrawn_count ? `<span class="fp-pill fp-pill-gold">${details.withdrawn_count} retirado(s) excluidos</span>` : ""}
        </div>

        <div class="fp-toolbar">
          <input id="inpSearchDetail" class="fp-input" value="${esc(state.detailSearch)}" placeholder="Buscar estudiante..." />
          <div class="fp-filter-pills">
            ${(
              [
                ["all", "Todos"],
                ["risk", "En riesgo"],
                ["neg", "Con negativas"],
                ["tardy", "Con atrasos"],
              ] as [typeof state.detailFilter, string][]
            )
              .map(
                ([k, lbl]) =>
                  `<button type="button" class="fp-tab ${state.detailFilter === k ? "is-active" : ""}" data-detail-filter="${k}">${lbl}</button>`
              )
              .join("")}
          </div>
        </div>

        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th class="fp-center" style="width:42px">N°</th>
                <th>Estudiante</th>
                <th class="fp-right" style="width:74px">Prom.</th>
                <th class="fp-right" style="width:78px">Asist.</th>
                <th class="fp-center" style="width:150px">Anotaciones</th>
                <th class="fp-right" style="width:110px">Atrasos</th>
                <th style="width:110px">Alerta</th>
              </tr>
            </thead>
            <tbody>
              ${
                filtered.length
                  ? filtered
                      .map((s) => {
                        const isSel = selected?.name === s.name;
                        return `
                          <tr class="fp-row-clickable ${isSel ? "fp-row-selected" : ""}" data-select-student="${esc(s.name)}">
                            <td class="fp-center fp-muted">${s.n_lista ?? "—"}</td>
                            <td><strong>${esc(s.name)}</strong></td>
                            <td class="fp-right fp-num"><strong>${esc(fmtNum(s.grade, 1))}</strong></td>
                            <td class="fp-right fp-num">${
                              s.att_status_kind === "ambiguous"
                                ? `<span class="fp-badge fp-badge-amb">Ambiguo</span>`
                                : s.attendance === null
                                ? `<span class="fp-muted">${s.att_status_kind === "source_missing" ? "Sin fuente" : s.att_status_kind === "unmatched" ? "No hallado" : s.att_status_kind === "empty_cell" ? "Vacío" : "—"}</span>`
                                : esc(fmtNum(s.attendance, 0)) + "%"
                            }</td>
                            <td class="fp-center">${
                              s.annotations_status === "ambiguous"
                                ? `<span class="fp-badge fp-badge-amb">Ambiguo</span>`
                                : s.positive === null || s.negative === null
                                ? `<span class="fp-badge fp-badge-miss">Sin fuente</span>`
                                : `<span class="fp-badge fp-badge-pos">+${s.positive}</span> <span class="fp-badge fp-badge-neg">-${s.negative}</span>${s.observations ? ` <span class="fp-badge fp-badge-obs">${s.observations}o</span>` : ""}`
                            }</td>
                            <td class="fp-right fp-num">${
                              s.tardies_status === "ambiguous"
                                ? `<span class="fp-badge fp-badge-amb">Ambiguo</span>`
                                : s.tardies === null
                                ? `<span class="fp-muted">Sin fuente</span>`
                                : s.tardies > 0
                                ? `<strong>${s.tardies}</strong> <span class="fp-muted">(${esc(s.tardies_time)})</span>`
                                : `<span class="fp-muted">0</span>`
                            }</td>
                            <td>${s.risk_alert ? `<span class="fp-badge fp-badge-risk">${esc(s.risk_alert)}</span>` : `<span class="fp-muted">—</span>`}</td>
                          </tr>`;
                      })
                      .join("")
                  : `<tr><td colspan="7" class="fp-center fp-muted" style="padding:18px">Sin estudiantes en este filtro.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </section>

      ${
        selected
          ? `<section class="fp-detail-box">
              <div class="fp-chart-head">
                <div>
                  <h3 class="fp-panel-title" style="margin:0">${esc(selected.name)}</h3>
                  <div class="fp-sub">
                    Promedio: <strong>${esc(fmtNum(selected.grade, 1))}</strong>
                    ${selected.grade_s1 || selected.grade_s2 ? ` (1°S: ${esc(fmtNum(selected.grade_s1, 1))} · 2°S: ${esc(fmtNum(selected.grade_s2, 1))})` : ""} ·
                    Asistencia: <strong>${selected.attendance === null ? "—" : esc(fmtNum(selected.attendance, 0)) + "%"}</strong>
                    ${selected.attendance_with_justified != null ? ` (+Justif: <strong>${esc(fmtNum(selected.attendance_with_justified, 1))}%</strong>)` : ""} ·
                    Atrasos: <strong>${selected.tardies === null ? "Sin fuente" : selected.tardies}</strong> ${selected.tardies_time ? `(${esc(selected.tardies_time)})` : ""}
                  </div>
                </div>
                <div class="fp-controls">
                  <button type="button" class="fp-btn fp-btn-primary fp-btn-ghost" data-open-dossier-key="${esc(selected.student_key || "")}" data-open-dossier-name="${esc(selected.name)}">Ficha integral histórica</button>
                  <button type="button" id="btnCloseStudentDetail" class="fp-btn fp-btn-ghost">Cerrar ficha</button>
                </div>
              </div>

              ${
                Object.keys(selected.subjects || {}).length
                  ? `<div>
                      <div class="fp-stat-lbl" style="margin-bottom:6px">Promedios por asignatura (${esc(rep.period)})</div>
                      <div class="fp-subj-grid">
                        ${Object.entries(selected.subjects)
                          .map(([subj, val]) => {
                            const isLow = typeof val === "number" && val < 4.0;
                            return `
                              <div class="fp-subj-chip">
                                <span>${esc(subj.replace(/^\(\*\*\)\s*/, ""))}</span>
                                <span class="fp-subj-grade ${isLow ? "is-low" : ""}">${esc(val ?? "—")}</span>
                              </div>`;
                          })
                          .join("")}
                      </div>
                    </div>`
                  : ""
              }

              <div>
                <div class="fp-chart-head" style="margin-bottom:6px">
                  <div class="fp-stat-lbl">Registros de convivencia del estudiante (${studentRecs.length})</div>
                  <button type="button" class="fp-chart-link" id="btnGoStudentAnn" data-ann-student="${esc(selected.name)}">Abrir en pestaña Anotaciones</button>
                </div>
                <div class="fp-rec-list" style="max-height:260px">
                  ${
                    studentRecs.length
                      ? studentRecs
                          .map(
                            (r) => `
                              <div class="fp-rec-card">
                                <div class="fp-rec-head">
                                  <div>${renderKindBadge(r.kind, r.type)} <strong>${esc(r.motivo || r.subject || "Registro")}</strong></div>
                                  <span class="fp-rec-meta">${esc(r.date)} · ${esc(r.author)}</span>
                                </div>
                                ${r.category || r.subject ? `<div class="fp-rec-meta">${esc([r.subject, r.category].filter(Boolean).join(" · "))}</div>` : ""}
                                ${r.detail ? `<div class="fp-rec-text">${esc(r.detail)}</div>` : ""}
                                ${r.agreements ? `<div class="fp-rec-meta"><strong>Acuerdos:</strong> ${esc(r.agreements)}</div>` : ""}
                              </div>`
                          )
                          .join("")
                      : `<div class="fp-muted">Sin anotaciones/observaciones individuales registradas en el rango actual.</div>`
                  }
                </div>
              </div>
            </section>`
          : ""
      }
    </div>
  `;
}

function renderAnotaciones(details: DetailsPayload | null | undefined): string {
  const allRecs = details?.annotations_records || [];
  const annSum = details?.annotations_summary;
  const studentNames = Array.from(new Set(allRecs.map((r) => r.student).filter(Boolean))).sort((a, b) =>
    a.localeCompare(b, "es")
  );
  const q = state.annSearch.trim().toLowerCase();
  const filtered = allRecs.filter((r) => {
    if (state.annKindFilter !== "all" && r.kind !== state.annKindFilter) return false;
    if (state.annStudentFilter && r.student !== state.annStudentFilter) return false;
    if (q) {
      const hay = `${r.student} ${r.subject} ${r.motivo} ${r.category} ${r.author} ${r.detail} ${r.agreements}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  return `
    <section class="fp-panel fp-stack">
      <div class="fp-chart-head">
        <div>
          <h2 class="fp-panel-title" style="margin:0">Bitácora de Anotaciones, Observaciones y Entrevistas (${filtered.length}/${allRecs.length})</h2>
          <div class="fp-sub">Solo visible en tu panel local privado. Nunca se exporta detalle individual a las presentaciones PPTX.</div>
        </div>
        ${
          annSum
            ? `<div class="fp-pill-row">
                <span class="fp-badge fp-badge-pos">Positivas: ${annSum.positive ?? 0}</span>
                <span class="fp-badge fp-badge-neg">Negativas: ${annSum.negative ?? 0}</span>
                <span class="fp-badge fp-badge-obs">Observaciones: ${annSum.observations ?? 0}</span>
                <span class="fp-badge fp-badge-ent">Entrevistas: ${annSum.interviews ?? 0}</span>
              </div>`
            : ""
        }
      </div>

      ${
        allRecs.length === 0
          ? `<div class="fp-muted" style="padding:14px">No hay registros individuales cargados aún. Usa <strong>Sincronizar rápido (CDP)</strong> para traer el historial desde Lirmi.</div>`
          : `<div class="fp-toolbar">
              <input id="inpSearchAnn" class="fp-input" value="${esc(state.annSearch)}" placeholder="Buscar por motivo, asignatura, detalle o docente..." />
              <select id="selAnnStudent" class="fp-select" style="max-width:260px">
                <option value="">Todos los estudiantes</option>
                ${studentNames
                  .map((n) => `<option value="${esc(n)}" ${n === state.annStudentFilter ? "selected" : ""}>${esc(n)}</option>`)
                  .join("")}
              </select>
            </div>
            <div class="fp-filter-pills">
              ${(
                [
                  ["all", "Todas"],
                  ["positive", "Positivas"],
                  ["negative", "Negativas"],
                  ["observations", "Observaciones"],
                  ["interviews", "Entrevistas"],
                ] as [typeof state.annKindFilter, string][]
              )
                .map(
                  ([k, lbl]) =>
                    `<button type="button" class="fp-tab ${state.annKindFilter === k ? "is-active" : ""}" data-ann-filter="${k}">${lbl}</button>`
                )
                .join("")}
            </div>
            <div class="fp-rec-list">
              ${
                filtered.length
                  ? filtered
                      .map(
                        (r) => `
                          <article class="fp-rec-card">
                            <div class="fp-rec-head">
                              <div>${renderKindBadge(r.kind, r.type)} <strong>${esc(r.student)}</strong></div>
                              <span class="fp-rec-meta">${esc(r.date)} · ${esc(r.author)}</span>
                            </div>
                            <div class="fp-rec-meta">${esc([r.subject, r.motivo, r.category].filter(Boolean).join(" · "))}</div>
                            ${r.detail ? `<div class="fp-rec-text">${esc(r.detail)}</div>` : ""}
                            ${r.agreements ? `<div class="fp-rec-meta"><strong>Acuerdos:</strong> ${esc(r.agreements)}</div>` : ""}
                          </article>`
                      )
                      .join("")
                  : `<div class="fp-muted" style="padding:16px">Ningún registro coincide con los filtros seleccionados.</div>`
              }
            </div>`
      }
    </section>
  `;
}

function renderAtrasosYRiesgo(details: DetailsPayload | null | undefined): string {
  const tardies = details?.tardies_summary;
  const studentsTardy = [...(details?.students_detail || [])]
    .filter((s) => (s.tardies ?? 0) > 0)
    .sort((a, b) => (b.tardies ?? 0) - (a.tardies ?? 0));
  const risks = details?.risk_students || [];

  return `
    <div class="fp-grid-2">
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Atrasos por Estudiante</h2>
          ${tardies ? `<span class="fp-pill fp-pill-navy">${tardies.total_tardies} atrasos · ${esc(tardies.accumulated_time || "—")}</span>` : ""}
        </div>
        ${
          tardies
            ? `<div class="fp-pill-row">
                ${tardies.students_tardy ? `<span class="fp-pill fp-pill-gold">Estudiantes: ${esc(tardies.students_tardy)}</span>` : ""}
                ${tardies.justified ? `<span class="fp-pill fp-pill-navy">Justificados: ${esc(tardies.justified)}</span>` : ""}
                ${tardies.daily_avg_label ? `<span class="fp-pill fp-pill-navy">Prom/día: ${esc(tardies.daily_avg_label)}</span>` : ""}
              </div>`
            : ""
        }
        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th>Estudiante</th>
                <th class="fp-right" style="width:76px">Atrasos</th>
                <th class="fp-right" style="width:74px">Justif.</th>
                <th class="fp-right" style="width:130px">Tiempo acum.</th>
              </tr>
            </thead>
            <tbody>
              ${
                studentsTardy.length
                  ? studentsTardy
                      .map(
                        (s) => `
                          <tr class="fp-row-clickable" data-open-dossier-key="${esc(s.student_key || "")}" data-open-dossier-name="${esc(s.name)}">
                            <td><strong>${esc(s.name)}</strong></td>
                            <td class="fp-right fp-num"><strong>${s.tardies}</strong></td>
                            <td class="fp-right fp-num">${s.tardies_justified}</td>
                            <td class="fp-right fp-num">${esc(s.tardies_time)}</td>
                          </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="4" class="fp-center fp-muted" style="padding:18px">Sin atrasos registrados o falta sincronizar vía CDP.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Alerta Temprana / Riesgo de Repitencia</h2>
          <span class="fp-pill ${risks.length ? "fp-pill-gold" : "fp-pill-navy"}">${risks.length} estudiante(s)</span>
        </div>
        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th>Estudiante</th>
                <th class="fp-center" style="width:88px">Asig. Insuf.</th>
                <th class="fp-right" style="width:76px">Asist.</th>
                <th class="fp-right" style="width:68px">Prom.</th>
                <th style="width:110px">Alerta</th>
              </tr>
            </thead>
            <tbody>
              ${
                risks.length
                  ? risks
                      .map(
                        (r) => `
                          <tr class="fp-row-clickable" data-open-dossier-key="" data-open-dossier-name="${esc(r.name)}">
                            <td><strong>${esc(r.name)}</strong></td>
                            <td class="fp-center">${esc(r.insufficient_subjects)}</td>
                            <td class="fp-right fp-num">${r.attendance === null ? "—" : esc(fmtNum(r.attendance, 0)) + "%"}</td>
                            <td class="fp-right fp-num">${esc(fmtNum(r.average, 1))}</td>
                            <td><span class="fp-badge fp-badge-risk">${esc(r.alert || "Alerta")}</span></td>
                          </tr>`
                      )
                      .join("")
                  : `<tr><td colspan="5" class="fp-center fp-muted" style="padding:18px">Sin estudiantes en alerta de repitencia.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </section>
    </div>
  `;
}

function renderRankingTable(title: string, rows: RankingRow[], isPercent: boolean): string {
  const body = rows.length
    ? rows
        .map((r) => {
          const badgeCls = r.rank === 1 ? "is-gold" : r.rank === 2 ? "is-silver" : r.rank === 3 ? "is-bronze" : "";
          return `
            <tr ${!state.projectorMode ? `class="fp-row-clickable" data-open-dossier-key="" data-open-dossier-name="${esc(r.name)}"` : ""}>
              <td class="fp-center"><span class="fp-rank-badge ${badgeCls}">${r.rank}°</span></td>
              <td>${esc(r.name)}</td>
              <td class="fp-num fp-right"><strong>${esc(fmtNum(r.value, 4))}${isPercent ? " %" : ""}</strong></td>
            </tr>`;
        })
        .join("")
    : `<tr><td colspan="3" class="fp-muted fp-center" style="padding:18px">Sin valores disponibles para este período.</td></tr>`;

  return `
    <section class="fp-panel">
      <div class="fp-chart-head" style="margin-bottom:10px">
        <h2 class="fp-panel-title" style="margin:0">${esc(title)}</h2>
        <span class="fp-pill fp-pill-navy">${rows.length} en cuadro</span>
      </div>
      <div class="fp-table-wrap">
        <table class="fp-table">
          <thead>
            <tr>
              <th class="fp-center" style="width:74px">Puesto</th>
              <th>Estudiante</th>
              <th class="fp-right" style="width:110px">${isPercent ? "Asistencia" : "Promedio"}</th>
            </tr>
          </thead>
          <tbody>${body}</tbody>
        </table>
      </div>
      <p class="fp-sub" style="margin:8px 0 0 0">Puestos compartidos en caso de empate; incluye todos los empatados en el 10° lugar.</p>
    </section>
  `;
}

function renderRankings(st: StatsData): string {
  if (state.privacyMode === "anonimo") {
    return `<section class="fp-panel"><h2 class="fp-panel-title">Modo Anónimo activo</h2><div class="fp-sub">Los rankings nominales y nombres de estudiantes están ocultos en el Modo Anónimo.</div></section>`;
  }
  return `
    <div class="fp-grid-2">
      ${renderRankingTable("Primeros lugares en notas", st.top_grade, false)}
      ${renderRankingTable("Primeros lugares en asistencia", st.top_attendance, true)}
    </div>
  `;
}

function renderNomina(rep: ReportData): string {
  const q = state.search.trim().toLowerCase();
  const rows = rep.students
    .map((s, idx) => ({ s, idx }))
    .filter(({ s }) => !q || s.name.toLowerCase().includes(q));

  return `
    <section class="fp-panel fp-stack">
      <div class="fp-chart-head">
        <div>
          <h2 class="fp-panel-title" style="margin:0">Datos del Curso y Nómina para PPTX</h2>
          <div class="fp-sub">Los cambios se validan con el esquema exacto de <code>scripts/generar.cjs</code>.</div>
        </div>
        <div class="fp-controls">
          ${state.dirty ? `<span class="fp-pill fp-pill-gold">Cambios sin guardar</span>` : ""}
          ${state.dash?.has_manual_edits ? `<button type="button" id="btnNominaRestore" class="fp-btn fp-btn-ghost">Restaurar oficial</button>` : ""}
          <button type="button" id="btnSaveDraft" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar cambios</button>
        </div>
      </div>

      <div class="fp-meta-grid">
        <label class="fp-field"><span>Curso</span><input id="inpCourse" class="fp-input" value="${esc(rep.course)}" /></label>
        <label class="fp-field"><span>Período</span><input id="inpPeriod" class="fp-input" value="${esc(rep.period)}" /></label>
        <label class="fp-field"><span>Fecha de corte</span><input id="inpCutoff" class="fp-input" value="${esc(rep.cutoff)}" /></label>
        <label class="fp-field"><span>Promedio curso (1-7)</span><input id="inpClassGrade" type="number" step="0.1" min="1" max="7" class="fp-input" value="${rep.classGrade ?? ""}" placeholder="null" /></label>
        <label class="fp-field"><span>Asistencia % (0-100)</span><input id="inpClassAtt" type="number" step="0.1" min="0" max="100" class="fp-input" value="${rep.classAttendance ?? ""}" placeholder="null" /></label>
        <label class="fp-field"><span>Anot. positivas</span><input id="inpPos" type="number" step="1" min="0" class="fp-input" value="${rep.positive ?? ""}" placeholder="null" /></label>
        <label class="fp-field"><span>Anot. negativas</span><input id="inpNeg" type="number" step="1" min="0" class="fp-input" value="${rep.negative ?? ""}" placeholder="null" /></label>
      </div>

      <div class="fp-toolbar" style="margin:0">
        <input id="inpSearchStudent" class="fp-input" value="${esc(state.search)}" placeholder="Buscar estudiante en nómina..." />
        <button type="button" id="btnAddStudent" class="fp-btn">+ Agregar estudiante</button>
      </div>

      <div class="fp-table-wrap">
        <table class="fp-table">
          <thead>
            <tr>
              <th style="width:46px" class="fp-center">#</th>
              <th>Nombre oficial</th>
              <th style="width:120px">Promedio</th>
              <th style="width:120px">Asistencia %</th>
              <th style="width:52px" class="fp-center">Quitar</th>
            </tr>
          </thead>
          <tbody>
            ${
              rows.length
                ? rows
                    .map(
                      ({ s, idx }) => `
                        <tr data-student-row="${idx}">
                          <td class="fp-center fp-muted">${idx + 1}</td>
                          <td><input class="fp-cell-input" data-st-field="name" value="${esc(s.name)}" /></td>
                          <td><input class="fp-cell-input fp-num" type="number" step="0.1" min="1" max="7" data-st-field="grade" value="${s.grade ?? ""}" placeholder="null" /></td>
                          <td><input class="fp-cell-input fp-num" type="number" step="0.1" min="0" max="100" data-st-field="attendance" value="${s.attendance ?? ""}" placeholder="null" /></td>
                          <td class="fp-center"><button type="button" class="fp-btn fp-btn-ghost" data-del-student="${idx}" title="Eliminar fila">${ICONS.trash}</button></td>
                        </tr>`
                    )
                    .join("")
                : `<tr><td colspan="5" class="fp-center fp-muted" style="padding:18px">Sin estudiantes en el filtro actual.</td></tr>`
            }
          </tbody>
        </table>
      </div>
    </section>
  `;
}

function renderHistorialTab(dash: DashboardPayload): string {
  const snaps = dash.history_snapshots || [];
  const backups = dash.db_backups || [];
  const curId = dash.current_snapshot_id;
  if (!state.compareAId && snaps.length >= 2) {
    state.compareAId = String(snaps[1].id);
    state.compareBId = String(snaps[0].id);
  }
  const comp = state.comparison;

  const fmtDelta = (v: number | null | undefined, suffix = "", invertBad = false) => {
    if (v === null || v === undefined) return `<span class="fp-muted">—</span>`;
    const cls = v === 0 ? "fp-muted" : (invertBad ? v < 0 : v > 0) ? "fp-pct-up" : "fp-pct-low";
    const sign = v > 0 ? "+" : "";
    return `<span class="${cls}">${sign}${esc(fmtNum(v, 2))}${suffix}</span>`;
  };

  return `
    <div class="fp-stack">
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Cortes Históricos Guardados (${snaps.length})</h2>
            <div class="fp-sub">Cada sincronización o carga oficial queda almacenada localmente en SQLite sin sobrescribir cortes anteriores ni duplicar importaciones idénticas.</div>
          </div>
          <button type="button" id="btnBackupHistoryDb" class="fp-btn" ${state.busy ? "disabled" : ""}>Crear respaldo SQLite</button>
        </div>

        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Curso · Período</th>
                <th>Corte</th>
                <th>Extraído</th>
                <th class="fp-right">Prom.</th>
                <th class="fp-right">Asist.</th>
                <th class="fp-center">Estado / Reunión</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              ${
                snaps.length
                  ? snaps
                      .map((s) => `
                        <tr class="${s.id === curId ? "fp-row-selected" : ""}">
                          <td class="fp-num">#${s.id}</td>
                          <td>
                            <strong>${esc(s.course)}</strong>
                            <div class="fp-sub">${esc(s.period)} (${s.student_count} est.)</div>
                          </td>
                          <td class="fp-num">${esc(s.cutoff)}${s.start_date ? `<div class="fp-sub">Desde ${esc(s.start_date)}</div>` : ""}</td>
                          <td class="fp-sub">${esc(s.extracted_at)}<div class="fp-sub">${esc(s.source_label)}</div></td>
                          <td class="fp-right fp-num"><strong>${esc(fmtNum(s.classGrade))}</strong></td>
                          <td class="fp-right fp-num">${s.classAttendance === null ? "—" : esc(fmtNum(s.classAttendance, 1)) + "%"}</td>
                          <td class="fp-center">
                            ${s.id === curId ? `<span class="fp-badge fp-badge-obs">En pantalla</span>` : ""}
                            ${(s.revision_no ?? 1) > 1 ? `<span class="fp-badge fp-badge-risk">Rev. ${s.revision_no}</span>` : s.is_latest_revision === false ? `<span class="fp-badge fp-badge-obs">Original</span>` : ""}
                            ${s.is_partial ? `<span class="fp-badge fp-badge-amb">Parcial</span>` : `<span class="fp-badge fp-badge-pos">Completo</span>`}
                            ${s.is_meeting_ref ? `<span class="fp-badge fp-badge-ent">${esc(s.meeting_label || "Reunión")}</span>` : ""}
                          </td>
                          <td>
                            <div class="fp-controls">
                              <button type="button" class="fp-btn fp-btn-ghost" data-load-snapshot="${s.id}">Cargar</button>
                              <button type="button" class="fp-btn fp-btn-ghost" data-toggle-meeting="${s.id}" data-meeting-cur="${s.is_meeting_ref ? "1" : "0"}">${s.is_meeting_ref ? "Quitar reunión" : "Ref. reunión"}</button>
                              <button type="button" class="fp-btn fp-btn-ghost" data-admin-action="delete_snapshot" data-admin-id="${s.id}">Eliminar</button>
                            </div>
                          </td>
                        </tr>`)
                      .join("")
                  : `<tr><td colspan="8" class="fp-center fp-muted" style="padding:18px">Aún no hay cortes históricos guardados. Sincroniza o carga un JSON para iniciar el historial.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Comparador de Dos Cortes Compatibles</h2>
            <div class="fp-sub">Solo compara cortes del mismo curso, año y período equivalente, distinguiendo ingresos/retiros en matrícula.</div>
          </div>
        </div>
        ${
          snaps.length < 2
            ? `<div class="fp-muted">Se necesitan al menos 2 cortes guardados para comparar evolución.</div>`
            : `<div class="fp-toolbar">
                <select id="selCompareA" class="fp-select" style="max-width:340px">
                  ${snaps.map((s) => `<option value="${s.id}" ${String(s.id) === state.compareAId ? "selected" : ""}>Base A (#${s.id}): ${esc(s.course)} · ${esc(s.period)} · ${esc(s.cutoff)}</option>`).join("")}
                </select>
                <select id="selCompareB" class="fp-select" style="max-width:340px">
                  ${snaps.map((s) => `<option value="${s.id}" ${String(s.id) === state.compareBId ? "selected" : ""}>Nuevo B (#${s.id}): ${esc(s.course)} · ${esc(s.period)} · ${esc(s.cutoff)}</option>`).join("")}
                </select>
                <button type="button" id="btnCompareSnapshots" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Comparar cortes</button>
              </div>`
        }
        ${
          comp
            ? !comp.compatible
              ? `<div class="fp-warn-banner"><strong>Comparación no aplicable:</strong> ${esc(comp.reason)}</div>`
              : `<div class="fp-stack">
                  <div class="${comp.same_start_date ? "fp-diff-box" : "fp-warn-banner"}">${esc(comp.range_note)}</div>
                  <div class="fp-kpi-4">
                    <article class="fp-panel">
                      <div class="fp-stat-lbl">Δ Promedio curso</div>
                      <div class="fp-stat-hero-val" style="margin:4px 0">${fmtDelta(comp.class_deltas?.grade_delta)}</div>
                      <div class="fp-stat-sub">${esc(fmtNum(comp.snapshot_a?.classGrade))} → ${esc(fmtNum(comp.snapshot_b?.classGrade))}</div>
                    </article>
                    <article class="fp-panel">
                      <div class="fp-stat-lbl">Δ Asistencia curso</div>
                      <div class="fp-stat-hero-val" style="margin:4px 0">${fmtDelta(comp.class_deltas?.att_delta, " pts")}</div>
                      <div class="fp-stat-sub">${esc(fmtNum(comp.snapshot_a?.classAttendance))}% → ${esc(fmtNum(comp.snapshot_b?.classAttendance))}%</div>
                    </article>
                    <article class="fp-panel">
                      <div class="fp-stat-lbl">Δ Convivencia (+ / -)</div>
                      <div class="fp-stat-val" style="margin:4px 0">${fmtDelta(comp.class_deltas?.pos_delta)} / ${fmtDelta(comp.class_deltas?.neg_delta, "", true)}</div>
                      <div class="fp-stat-sub">Positivas y negativas grupales</div>
                    </article>
                    <article class="fp-panel">
                      <div class="fp-stat-lbl">Población comparada</div>
                      <div class="fp-stat-val" style="margin:4px 0">${comp.population?.compared ?? 0}</div>
                      <div class="fp-stat-sub">+${comp.population?.entered.length ?? 0} ingreso(s) · -${comp.population?.exited.length ?? 0} salida(s)</div>
                    </article>
                  </div>
                  <div class="fp-table-wrap">
                    <table class="fp-table">
                      <thead>
                        <tr>
                          <th>Estudiante</th>
                          <th class="fp-right">Prom. A → B</th>
                          <th class="fp-right">Δ Prom.</th>
                          <th class="fp-right">Asist. A → B</th>
                          <th class="fp-right">Δ Asist.</th>
                          <th class="fp-right">Δ Neg.</th>
                          <th class="fp-right">Δ Atrasos</th>
                        </tr>
                      </thead>
                      <tbody>
                        ${(comp.student_deltas || [])
                          .map(
                            (r) => `
                              <tr class="fp-row-clickable" data-open-dossier-key="${esc(r.student_key)}" data-open-dossier-name="${esc(r.name)}">
                                <td><strong>${esc(r.name)}</strong></td>
                                <td class="fp-right fp-num">${esc(fmtNum(r.grade_a, 1))} → ${esc(fmtNum(r.grade_b, 1))}</td>
                                <td class="fp-right fp-num">${fmtDelta(r.grade_delta)}</td>
                                <td class="fp-right fp-num">${r.att_a === null ? "—" : fmtNum(r.att_a, 0) + "%"} → ${r.att_b === null ? "—" : fmtNum(r.att_b, 0) + "%"}</td>
                                <td class="fp-right fp-num">${fmtDelta(r.att_delta, "%")}</td>
                                <td class="fp-right fp-num">${fmtDelta(r.neg_delta, "", true)}</td>
                                <td class="fp-right fp-num">${fmtDelta(r.tardies_delta, "", true)}</td>
                              </tr>`
                          )
                          .join("")}
                      </tbody>
                    </table>
                  </div>
                </div>`
            : ""
        }
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Respaldos SQLite (${backups.length})</h2>
        </div>
        <div class="fp-files-list">
          ${
            backups.length
              ? backups
                  .map(
                    (b) => `
                      <div class="fp-file-row">
                        <div>
                          <div class="fp-file-name">${esc(b.name)}</div>
                          <div class="fp-sub">${esc(b.size_kb)} KB · ${esc(b.modified)}</div>
                        </div>
                        <button type="button" class="fp-btn fp-btn-ghost" data-restore-db="${esc(b.path)}" ${state.busy ? "disabled" : ""}>Restaurar respaldo</button>
                      </div>`
                  )
                  .join("")
              : `<div class="fp-muted">Sin respaldos manuales o automáticos en esta carpeta aún.</div>`
          }
        </div>
      </section>
      ${
        dash.storage_summary
          ? `<section class="fp-panel fp-stack" id="panelStorageAdmin">
              <div class="fp-chart-head">
                <div>
                  <h2 class="fp-panel-title" style="margin:0">Administración y Almacenamiento Local</h2>
                  <div class="fp-sub">Base SQLite: ${esc(dash.storage_summary.db_kb)} KB · Descargas temp: ${esc(dash.storage_summary.downloads_kb)} KB (${dash.storage_summary.downloads_count}) · Respaldos: ${esc(dash.storage_summary.backups_kb)} KB (${dash.storage_summary.backups_count}). Tus borradores y PPTX editados no se borran al limpiar sesión.</div>
                </div>
              </div>
              ${
                state.adminPending
                  ? `<div class="fp-warn-banner">
                      <div><strong>Confirmar acción:</strong> ${esc(state.adminPending.preview)}</div>
                      <div class="fp-toolbar" style="margin-top:6px">
                        <button type="button" id="btnConfirmAdminAction" class="fp-btn fp-btn-primary">Confirmar</button>
                        <button type="button" id="btnCancelAdminAction" class="fp-btn">Cancelar</button>
                      </div>
                    </div>`
                  : ""
              }
              <div class="fp-grid-2">
                <div class="fp-stack">
                  <div class="fp-stat-lbl">Años y Cursos en SQLite</div>
                  ${(dash.storage_summary.years || [])
                    .map(
                      (y) => `
                        <div class="fp-file-row">
                          <span><strong>Año ${y.school_year}</strong> · ${y.course_count} curso(s) · ${y.snap_count} corte(s) ${y.all_archived ? "(Archivado)" : ""}</span>
                          <div class="fp-controls">
                            ${!y.all_archived ? `<button type="button" class="fp-btn fp-btn-ghost" data-admin-action="archive_year" data-admin-id="${y.school_year}" data-admin-year="${y.school_year}">Archivar año</button>` : ""}
                            <button type="button" class="fp-btn fp-btn-ghost" data-admin-action="delete_year" data-admin-id="${y.school_year}" data-admin-year="${y.school_year}">Eliminar año</button>
                          </div>
                        </div>`
                    )
                    .join("")}
                </div>
                <div class="fp-stack">
                  <div class="fp-stat-lbl">Cursos individuales</div>
                  ${(dash.storage_summary.courses || [])
                    .map(
                      (c) => `
                        <div class="fp-file-row">
                          <span><strong>${esc(c.course_name)}</strong> (${c.school_year}) · ${c.snap_count} corte(s)</span>
                          <button type="button" class="fp-btn fp-btn-ghost" data-admin-action="delete_course" data-admin-id="${c.id}">Eliminar curso</button>
                        </div>`
                    )
                    .join("")}
                </div>
              </div>
            </section>`
          : ""
      }
    </div>
  `;
}

function alertStatusBadge(status: string): string {
  const s = (status || "").toLowerCase();
  if (s === "open") return `<span class="fp-badge fp-badge-risk">Abierta (local)</span>`;
  if (s === "reviewed") return `<span class="fp-badge fp-badge-pos">En revisión</span>`;
  if (s === "snoozed") return `<span class="fp-badge fp-badge-obs">Pospuesta</span>`;
  if (s === "dismissed") return `<span class="fp-badge fp-badge-obs">Descartada</span>`;
  if (s === "closed") return `<span class="fp-badge fp-badge-pos">Cerrada</span>`;
  return `<span class="fp-badge fp-badge-obs">${esc(status)}</span>`;
}

function alertSeverityBadge(sev: string): string {
  const s = (sev || "").toLowerCase();
  return s === "alta" || s === "high"
    ? `<span class="fp-badge fp-badge-neg">Alta</span>`
    : `<span class="fp-badge fp-badge-risk">Media</span>`;
}

function renderMiJefaturaHoyTab(dash: DashboardPayload): string {
  const act = dash.active_jefatura;
  if (!act) {
    return `<section class="fp-panel"><div class="fp-muted">Sincroniza o carga un corte para activar alertas locales, agenda de entrevistas y seguimiento.</div></section>`;
  }

  const overdue = act.overdue || [];
  const upcoming = act.agenda_upcoming || [];
  const allAlerts = act.alerts || [];
  const openAlerts = allAlerts.filter((a) => ["open", "reviewed", "snoozed"].includes(a.status));
  const interviews = act.interviews || [];
  const commitments = act.commitments || [];
  const referrals = act.referrals || [];
  const imps = act.recent_improvements || [];
  const drops = act.recent_drops || [];
  const rules = state.rulesDraft.length ? state.rulesDraft : act.rules || [];

  const activeAlerts = allAlerts.filter((a) => {
    const dimOk = state.alertDimFilter === "all" || a.dimension === state.alertDimFilter;
    const stOk =
      state.alertStatusFilter === "all"
        ? true
        : state.alertStatusFilter === "active"
          ? ["open", "reviewed", "snoozed"].includes(a.status)
          : a.status === state.alertStatusFilter;
    return dimOk && stOk;
  });

  const subTabs: [typeof state.hoySubTab, string][] = [
    ["agenda", `Agenda (${overdue.length + upcoming.length})`],
    ["alertas", `Alertas locales (${openAlerts.length})`],
    ["seguimiento", `Seguimiento (${commitments.filter((c) => ["pending", "in_progress"].includes(c.status)).length})`],
    ["reglas", `Reglas (${rules.filter((r) => r.enabled).length}/${rules.length})`],
  ];

  const renderAgendaRows = (items: AgendaItem[], emptyMsg: string, isOverdue = false) =>
    items.length
      ? items
          .map(
            (it) => `
              <div class="fp-rec-card">
                <div class="fp-rec-head">
                  <div>
                    <span class="fp-badge ${isOverdue ? "fp-badge-neg" : "fp-badge-obs"}">${esc(it.item_type === "commitment" ? "Compromiso" : it.item_type === "interview" ? "Entrevista" : it.item_type === "referral" ? "Derivación" : "Revisión")}</span>
                    <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(it.student_key)}" data-open-dossier-name="${esc(it.student_name)}"><strong>${esc(it.student_name)}</strong></button>
                  </div>
                  <span class="fp-rec-meta">${esc(it.date)} · ${esc(it.responsible)}</span>
                </div>
                <div class="fp-rec-text">${esc(it.title)}</div>
              </div>`
          )
          .join("")
      : `<div class="fp-muted">${esc(emptyMsg)}</div>`;

  let bodyHtml = "";
  if (state.hoySubTab === "agenda") {
    bodyHtml = `
      <div class="fp-grid-2">
        <section class="fp-panel fp-stack">
          <div class="fp-chart-head">
            <h2 class="fp-panel-title" style="margin:0">Vencimientos pendientes (${overdue.length})</h2>
            <span class="fp-pill fp-pill-navy">Prioritario</span>
          </div>
          <div class="fp-rec-list">${renderAgendaRows(overdue, "Sin compromisos o revisiones vencidas.")}</div>
        </section>
        <section class="fp-panel fp-stack">
          <div class="fp-chart-head">
            <h2 class="fp-panel-title" style="margin:0">Agenda próximos 7 días (${upcoming.length})</h2>
            <span class="fp-pill fp-pill-navy">Semana</span>
          </div>
          <div class="fp-rec-list">${renderAgendaRows(upcoming, "Sin entrevistas ni revisiones en los próximos 7 días.")}</div>
        </section>
      </div>
      ${
        imps.length || drops.length
          ? `<div class="fp-grid-2">
              <section class="fp-panel fp-stack">
                <h2 class="fp-panel-title" style="margin:0">Mejoras recientes entre últimos cortes (${imps.length})</h2>
                ${
                  imps.length
                    ? imps
                        .map(
                          (x) => `
                            <div class="fp-file-row">
                              <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(x.student_key)}" data-open-dossier-name="${esc(x.name)}"><strong>${esc(x.name)}</strong></button>
                              <span class="fp-sub">${x.grade_delta != null ? `Prom ${fmtDelta(x.grade_delta)}` : ""} ${x.att_delta != null ? `· Asist ${fmtDelta(x.att_delta, "%")}` : ""}</span>
                            </div>`
                        )
                        .join("")
                    : `<div class="fp-muted">Sin mejoras destacadas respecto del corte comparable anterior.</div>`
                }
              </section>
              <section class="fp-panel fp-stack">
                <h2 class="fp-panel-title" style="margin:0">Descensos recientes a observar (${drops.length})</h2>
                ${
                  drops.length
                    ? drops
                        .map(
                          (x) => `
                            <div class="fp-file-row">
                              <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(x.student_key)}" data-open-dossier-name="${esc(x.name)}"><strong>${esc(x.name)}</strong></button>
                              <span class="fp-sub">${x.grade_delta != null ? `Prom ${fmtDelta(x.grade_delta)}` : ""} ${x.att_delta != null ? `· Asist ${fmtDelta(x.att_delta, "%")}` : ""}</span>
                            </div>`
                        )
                        .join("")
                    : `<div class="fp-muted">Sin descensos pronunciados respecto del corte comparable anterior.</div>`
                }
              </section>
            </div>`
          : ""
      }`;
  } else if (state.hoySubTab === "alertas") {
    bodyHtml = `
      <section class="fp-panel fp-stack">
        <div class="fp-toolbar" style="justify-content:space-between">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Alertas locales detectadas (${activeAlerts.length})</h2>
            <div class="fp-sub">Reglas configurables locales sobre SQLite. No reemplazan la columna de alerta oficial de Lirmi ni evalúan faltantes como favorables.</div>
          </div>
          <div class="fp-toolbar">
            <select id="selAlertDimFilter" class="fp-select">
              <option value="all" ${state.alertDimFilter === "all" ? "selected" : ""}>Todas las dimensiones</option>
              <option value="rendimiento" ${state.alertDimFilter === "rendimiento" ? "selected" : ""}>Rendimiento</option>
              <option value="asistencia" ${state.alertDimFilter === "asistencia" ? "selected" : ""}>Asistencia</option>
              <option value="puntualidad" ${state.alertDimFilter === "puntualidad" ? "selected" : ""}>Puntualidad</option>
              <option value="convivencia" ${state.alertDimFilter === "convivencia" ? "selected" : ""}>Convivencia</option>
              <option value="compromisos" ${state.alertDimFilter === "compromisos" ? "selected" : ""}>Compromisos</option>
            </select>
            <select id="selAlertStatusFilter" class="fp-select">
              <option value="active" ${state.alertStatusFilter === "active" ? "selected" : ""}>Activas (abiertas/revisión/pospuestas)</option>
              <option value="open" ${state.alertStatusFilter === "open" ? "selected" : ""}>Solo abiertas</option>
              <option value="snoozed" ${state.alertStatusFilter === "snoozed" ? "selected" : ""}>Pospuestas</option>
              <option value="closed" ${state.alertStatusFilter === "closed" ? "selected" : ""}>Cerradas</option>
              <option value="dismissed" ${state.alertStatusFilter === "dismissed" ? "selected" : ""}>Descartadas</option>
              <option value="all" ${state.alertStatusFilter === "all" ? "selected" : ""}>Todas</option>
            </select>
          </div>
        </div>
        <div class="fp-rec-list">
          ${
            activeAlerts.length
              ? activeAlerts
                  .map(
                    (a) => `
                      <div class="fp-rec-card">
                        <div class="fp-rec-head">
                          <div>
                            ${alertSeverityBadge(a.severity)}
                            ${alertStatusBadge(a.status)}
                            <span class="fp-badge fp-badge-obs">${esc(a.dimension)}</span>
                            <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(a.student_key)}" data-open-dossier-name="${esc(a.student_name)}"><strong>${esc(a.student_name)}</strong></button>
                          </div>
                          <span class="fp-rec-meta">${esc(a.period)}${a.snooze_until ? ` · Pospuesta hasta ${esc(a.snooze_until)}` : ""}</span>
                        </div>
                        <div class="fp-rec-text"><strong>Evidencia:</strong> ${esc(a.evidence)}</div>
                        <div class="fp-sub"><strong>Sugerencia:</strong> ${esc(a.next_action)}${a.dismiss_reason ? ` · <em>Motivo descarte: ${esc(a.dismiss_reason)}</em>` : ""}</div>
                        <div class="fp-toolbar" style="margin-top:6px">
                          <button type="button" class="fp-btn fp-btn-ghost" data-open-dossier-key="${esc(a.student_key)}" data-open-dossier-name="${esc(a.student_name)}">Abrir Ficha</button>
                          ${
                            ["open", "reviewed", "snoozed"].includes(a.status)
                              ? `<button type="button" class="fp-btn fp-btn-ghost" data-alert-action="review" data-alert-id="${a.id}" ${state.busy ? "disabled" : ""}>Marcar en revisión</button>
                                 <button type="button" class="fp-btn fp-btn-ghost" data-alert-action="snooze" data-alert-id="${a.id}" ${state.busy ? "disabled" : ""}>Posponer +7d</button>
                                 <button type="button" class="fp-btn fp-btn-ghost" data-alert-dismiss-open="${a.id}" ${state.busy ? "disabled" : ""}>Descartar...</button>
                                 <button type="button" class="fp-btn fp-btn-ghost" data-alert-action="close" data-alert-id="${a.id}" ${state.busy ? "disabled" : ""}>Cerrar</button>`
                              : `<button type="button" class="fp-btn fp-btn-ghost" data-alert-action="reopen" data-alert-id="${a.id}" ${state.busy ? "disabled" : ""}>Reabrir</button>`
                          }
                        </div>
                        ${
                          state.alertDismissId === a.id
                            ? `<div class="fp-toolbar" style="margin-top:8px">
                                <input type="text" id="inpAlertDismissReason" class="fp-input" style="flex:1" placeholder="Motivo obligatorio para descartar esta alerta..." value="${esc(state.alertDismissReason)}" />
                                <button type="button" id="btnConfirmAlertDismiss" class="fp-btn fp-btn-primary" data-alert-id="${a.id}">Confirmar descarte</button>
                                <button type="button" id="btnCancelAlertDismiss" class="fp-btn">Cancelar</button>
                              </div>`
                            : ""
                        }
                      </div>`
                  )
                  .join("")
              : `<div class="fp-muted">Sin alertas locales en este filtro.</div>`
          }
        </div>
        ${
          (act.ambiguous_events || []).length
            ? `<div class="fp-warn-banner" style="margin-top:8px">
                <strong>Vínculos ambiguos o pendientes de conciliación manual (${(act.ambiguous_events || []).length})</strong>
                <div class="fp-sub">Homónimos o eventos sin RUN no se asignan automáticamente. Rectifica aquí con motivo auditable:</div>
                <div class="fp-rec-list" style="margin-top:6px">
                  ${(act.ambiguous_events || [])
                    .map(
                      (ev) => `
                        <div class="fp-rec-card">
                          <div class="fp-rec-head">
                            <strong>${esc(ev.student_name)}</strong>
                            <span class="fp-rec-meta">${esc(ev.event_date)} · ${esc(ev.event_kind)} · ${esc(ev.title)}</span>
                          </div>
                          <div class="fp-toolbar" style="margin-top:6px">
                            <select class="fp-select" data-rectify-sel="${ev.id}">
                              <option value="">-- Elegir estudiante --</option>
                              ${ev.candidates
                                .map(
                                  (c) =>
                                    `<option value="${esc(c.student_key)}" ${state.rectifyTargets[ev.id] === c.student_key ? "selected" : ""}>${c.n_lista ? `#${c.n_lista} ` : ""}${esc(c.canonical_name)} (${esc(c.student_key)})</option>`
                                )
                                .join("")}
                            </select>
                            <input type="text" class="fp-input" style="flex:1" data-rectify-reason="${ev.id}" placeholder="Motivo de verificación..." value="${esc(state.rectifyReasons[ev.id] || "")}" />
                            <button type="button" class="fp-btn fp-btn-primary" data-rectify-go="${ev.id}">Vincular</button>
                          </div>
                        </div>`
                    )
                    .join("")}
                </div>
              </div>`
            : ""
        }
      </section>`;
  } else if (state.hoySubTab === "seguimiento") {
    bodyHtml = `
      <div class="fp-stack">
        <section class="fp-panel fp-stack">
          <div class="fp-chart-head">
            <h2 class="fp-panel-title" style="margin:0">Compromisos activos e históricos (${commitments.length})</h2>
            <span class="fp-sub">Al cerrar un compromiso en un corte posterior, la evidencia se conserva sin atribuir causalidad automática.</span>
          </div>
          <div class="fp-rec-list">
            ${
              commitments.length
                ? commitments
                    .map(
                      (c) => `
                        <div class="fp-rec-card">
                          <div class="fp-rec-head">
                            <div>
                              <span class="fp-badge ${c.status === "fulfilled" ? "fp-badge-pos" : c.status === "not_fulfilled" ? "fp-badge-neg" : "fp-badge-risk"}">${esc(c.status)}</span>
                              <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(c.student_key)}" data-open-dossier-name="${esc(c.student_name)}"><strong>${esc(c.student_name)}</strong></button>
                            </div>
                            <span class="fp-rec-meta">Plazo: ${esc(c.due_date)} · Resp: ${esc(c.responsible)}</span>
                          </div>
                          <div class="fp-rec-text">${esc(c.action_text)}</div>
                          ${c.outcome_note ? `<div class="fp-sub"><strong>Resultado observado:</strong> ${esc(c.outcome_note)}${c.outcome_snapshot_id ? ` (Corte #${c.outcome_snapshot_id})` : ""}</div>` : ""}
                          <div class="fp-toolbar" style="margin-top:6px">
                            <button type="button" class="fp-btn fp-btn-ghost" data-open-outcome="${c.id}">Registrar resultado</button>
                          </div>
                          ${
                            state.outcomeCommitId === c.id
                              ? `<div class="fp-toolbar" style="margin-top:8px">
                                  <select id="selOutcomeStatus" class="fp-select">
                                    <option value="in_progress" ${state.outcomeStatus === "in_progress" ? "selected" : ""}>En progreso</option>
                                    <option value="fulfilled" ${state.outcomeStatus === "fulfilled" ? "selected" : ""}>Cumplido</option>
                                    <option value="partial" ${state.outcomeStatus === "partial" ? "selected" : ""}>Parcial</option>
                                    <option value="not_fulfilled" ${state.outcomeStatus === "not_fulfilled" ? "selected" : ""}>No cumplido</option>
                                  </select>
                                  <input type="text" id="inpOutcomeNote" class="fp-input" style="flex:1" placeholder="Observación de resultado en este corte..." value="${esc(state.outcomeNote)}" />
                                  <button type="button" id="btnSaveOutcome" class="fp-btn fp-btn-primary" data-commit-id="${c.id}">Guardar resultado</button>
                                  <button type="button" id="btnCancelOutcome" class="fp-btn">Cancelar</button>
                                </div>`
                              : ""
                          }
                        </div>`
                    )
                    .join("")
                : `<div class="fp-muted">Sin compromisos asignados aún. Abre la Ficha Integral de un estudiante para asignar uno.</div>`
            }
          </div>
        </section>
        <div class="fp-grid-2">
          <section class="fp-panel fp-stack">
            <h2 class="fp-panel-title" style="margin:0">Entrevistas locales (${interviews.length})</h2>
            <div class="fp-rec-list">
              ${
                interviews.length
                  ? interviews
                      .map(
                        (iv) => `
                          <div class="fp-rec-card">
                            <div class="fp-rec-head">
                              <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(iv.student_key)}" data-open-dossier-name="${esc(iv.student_name)}"><strong>${esc(iv.student_name)}</strong></button>
                              <span class="fp-rec-meta">${esc(iv.interview_date)} · ${esc(iv.status)}</span>
                            </div>
                            <div class="fp-rec-text">${esc(iv.topic)}</div>
                            <div class="fp-sub">${esc(iv.participants)}${iv.linked_event_ref ? ` · Ref: ${esc(iv.linked_event_ref)}` : ""}</div>
                          </div>`
                      )
                      .join("")
                  : `<div class="fp-muted">Sin entrevistas locales registradas.</div>`
              }
            </div>
          </section>
          <section class="fp-panel fp-stack">
            <h2 class="fp-panel-title" style="margin:0">Derivaciones internas (${referrals.length})</h2>
            <div class="fp-rec-list">
              ${
                referrals.length
                  ? referrals
                      .map(
                        (rf) => `
                          <div class="fp-rec-card">
                            <div class="fp-rec-head">
                              <div>
                                <span class="fp-badge fp-badge-obs">${esc(rf.target_area)}</span>
                                <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(rf.student_key)}" data-open-dossier-name="${esc(rf.student_name)}"><strong>${esc(rf.student_name)}</strong></button>
                              </div>
                              <span class="fp-rec-meta">${esc(rf.referral_date)} · ${esc(rf.status)}</span>
                            </div>
                            <div class="fp-rec-text">${esc(rf.reason_summary)}</div>
                            <div class="fp-toolbar" style="margin-top:6px">
                              <button type="button" class="fp-btn fp-btn-ghost" data-ref-id="${rf.id}" data-ref-status="in_follow_up">En seguimiento</button>
                              <button type="button" class="fp-btn fp-btn-ghost" data-ref-id="${rf.id}" data-ref-status="closed">Cerrar derivación</button>
                            </div>
                          </div>`
                      )
                      .join("")
                  : `<div class="fp-muted">Sin derivaciones internas activas.</div>`
              }
            </div>
          </section>
        </div>
      </div>`;
  } else {
    bodyHtml = `
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Reglas configurables de alerta temprana</h2>
            <div class="fp-sub">Cada regla evalúa únicamente datos completos/válidos. Al guardar se re-evalúa el último corte del curso.</div>
          </div>
          <button type="button" id="btnSaveAlertRules" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar reglas y re-evaluar</button>
        </div>
        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th>Activa</th>
                <th>Dimensión</th>
                <th>Regla</th>
                <th class="fp-right">Umbral principal</th>
                <th class="fp-right">Umbral secundario</th>
              </tr>
            </thead>
            <tbody>
              ${rules
                .map(
                  (r, idx) => `
                    <tr>
                      <td class="fp-center"><input type="checkbox" data-rule-enabled="${idx}" ${r.enabled ? "checked" : ""} /></td>
                      <td><span class="fp-badge fp-badge-obs">${esc(r.dimension)}</span></td>
                      <td>
                        <strong>${esc(r.label)}</strong>
                        <div class="fp-sub">${esc(r.description)}</div>
                      </td>
                      <td class="fp-right"><input type="number" step="0.1" class="fp-input-sm" data-rule-thresh="${idx}" value="${esc(r.threshold)}" /></td>
                      <td class="fp-right"><input type="number" step="0.1" class="fp-input-sm" data-rule-sec="${idx}" value="${esc(r.secondary_threshold)}" /></td>
                    </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </section>`;
  }

  return `
    <div class="fp-stack">
      <div class="fp-kpi-4">
        <article class="fp-panel">
          <div class="fp-stat-lbl">Compromisos / rev. vencidos</div>
          <div class="fp-stat-hero-val" style="margin:4px 0;${overdue.length ? "color:var(--fp-coral)" : ""}">${overdue.length}</div>
          <div class="fp-stat-sub">Plazo anterior o igual a hoy</div>
        </article>
        <article class="fp-panel">
          <div class="fp-stat-lbl">Agenda próximos 7 días</div>
          <div class="fp-stat-hero-val" style="margin:4px 0">${upcoming.length}</div>
          <div class="fp-stat-sub">Entrevistas, revisiones y metas</div>
        </article>
        <article class="fp-panel">
          <div class="fp-stat-lbl">Alertas locales activas</div>
          <div class="fp-stat-hero-val" style="margin:4px 0">${openAlerts.length}</div>
          <div class="fp-stat-sub">Configurables (separadas de Lirmi oficial)</div>
        </article>
        <article class="fp-panel">
          <div class="fp-stat-lbl">Cambios entre cortes</div>
          <div class="fp-stat-val" style="margin:4px 0">+${imps.length} / -${drops.length}</div>
          <div class="fp-stat-sub">Mejoras y descensos detectados</div>
        </article>
      </div>
      <div class="fp-pills" role="tablist">
        ${subTabs
          .map(
            ([k, lbl]) =>
              `<button type="button" class="fp-pill ${state.hoySubTab === k ? "is-active" : ""}" data-hoy-sub="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
      ${bodyHtml}
    </div>
  `;
}

function renderBandPill(band: string, icon: string, text: string): string {
  const cls =
    band === "destacado"
      ? "fp-badge-pos"
      : band === "adecuado"
      ? "fp-badge-obs"
      : band === "seguimiento"
      ? "fp-badge-ent"
      : band === "insuficiente"
      ? "fp-badge-neg"
      : "fp-badge-miss";
  return `<span class="fp-badge ${cls}">${esc(icon)} ${esc(text)}</span>`;
}

function renderAnalisisTab(dash: DashboardPayload): string {
  const ped = dash.pedagogical;
  if (!ped || !ped.has_snapshot) {
    return `
      <section class="fp-panel fp-stack">
        <h2 class="fp-panel-title" style="margin:0">Análisis Pedagógico y Reconocimiento</h2>
        <p class="fp-sub" style="margin:0">Sincroniza al menos un corte histórico (SQLite) para analizar asignaturas, matriz multidimensional, patrones temporales y reconocimientos.</p>
      </section>`;
  }

  const isPrivate = !state.projectorMode;
  const subTabs: ["radar" | "matriz" | "patrones" | "reconocimientos", string][] = isPrivate
    ? [
        ["radar", `Radar y Mapa de Calor (${ped.subjects_radar.length})`],
        ["matriz", "Matriz Descriptiva (4D)"],
        ["patrones", "Patrones Temporales"],
        ["reconocimientos", `Reconocimientos y Metas (${ped.recognitions.length} / ${ped.goals.length})`],
      ]
    : [
        ["radar", `Radar Agregado (${ped.subjects_radar.length})`],
        ["patrones", "Patrones Temporales (Agregado)"],
        ["reconocimientos", `Metas Colectivas (${ped.goals.length})`],
      ];
  if (!isPrivate && state.analisisSubTab === "matriz") {
    state.analisisSubTab = "radar";
  }

  const bandLegend = `
    <div class="fp-stack" style="gap:4px">
      <div class="fp-pill-row">
        ${renderBandPill("destacado", "★", "Destacado (6,0–7,0)")}
        ${renderBandPill("adecuado", "✓", "Adecuado (5,0–5,9)")}
        ${renderBandPill("seguimiento", "◐", "Seguimiento (4,0–4,9)")}
        ${renderBandPill("insuficiente", "!", "Insuficiente (1,0–3,9)")}
        ${renderBandPill("sin_dato", "—", "Sin dato")}
      </div>
      <div class="fp-sub">Tramos continuos sin huecos sobre [1,0–7,0]. El rango 5,0–5,9 corresponde a <strong>✓ Adecuado</strong> (identificable por ícono y etiqueta, sin depender del color).</div>
    </div>`;

  let bodyHtml = "";

  if (state.analisisSubTab === "radar") {
    const subjNames = ped.subjects_radar.map((s) => s.subject);
    const q = state.heatSearch.trim().toLowerCase();
    const selSubj = state.heatSubjFilter && subjNames.includes(state.heatSubjFilter) ? state.heatSubjFilter : "";
    const filteredHeat = ped.heatmap_rows.filter((r) => {
      if (q && !r.name.toLowerCase().includes(q)) return false;
      if (state.heatBandFilter !== "all") {
        if (selSubj) {
          if (r.cells[selSubj]?.band !== state.heatBandFilter) return false;
        } else if (r.grade_band.band !== state.heatBandFilter) {
          return false;
        }
      }
      return true;
    });

    bodyHtml = `
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Radar de Rendimiento por Asignatura</h2>
            <div class="fp-sub">
              Promedio general oficial: <strong>${ped.official_class_grade === null || ped.official_class_grade === undefined ? "Sin dato" : esc(fmtNum(ped.official_class_grade, 1))}</strong>
              · Media aritmética de estudiantes evaluados: <strong>${ped.computed_overall_mean === null || ped.computed_overall_mean === undefined ? "Sin notas válidas" : esc(fmtNum(ped.computed_overall_mean, 2))}</strong>
              (denominador ${ped.valid_overall_count ?? 0} válidos / matrícula ${ped.total_enrolled ?? 0}) · Corte ${esc(ped.cutoff || "—")} · Fuente: <strong>${esc(ped.source_label || dash.source_label || "Lirmi")}</strong>
            </div>
          </div>
        </div>
        ${bandLegend}
        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th>Asignatura</th>
                <th class="fp-right">Media</th>
                <th class="fp-right">Válidos / Faltantes</th>
                <th>Distribución continua por tramo</th>
              </tr>
            </thead>
            <tbody>
              ${
                ped.subjects_radar.length
                  ? ped.subjects_radar
                      .map((s) => {
                        const tot = Math.max(1, s.valid_count + s.missing_count);
                        const wD = Math.round((100 * s.bands.destacado) / tot);
                        const wA = Math.round((100 * s.bands.adecuado) / tot);
                        const wS = Math.round((100 * s.bands.seguimiento) / tot);
                        const wI = Math.round((100 * s.bands.insuficiente) / tot);
                        return `
                          <tr>
                            <td><strong>${esc(s.subject)}</strong></td>
                            <td class="fp-right fp-num">${s.mean === null ? `<span class="fp-muted">Sin notas válidas</span>` : `<strong>${esc(fmtNum(s.mean, 2))}</strong>`}</td>
                            <td class="fp-right fp-num">${s.valid_count} válidos / ${s.missing_count} sin dato (${esc(fmtNum(s.coverage_pct, 0))}%)</td>
                            <td>
                              <div style="display:flex;height:10px;border-radius:999px;overflow:hidden;background:var(--fp-surface-muted);margin-bottom:4px">
                                <span style="width:${wD}%;background:#1e8449" title="Destacado: ${s.bands.destacado}"></span>
                                <span style="width:${wA}%;background:#202060" title="Adecuado: ${s.bands.adecuado}"></span>
                                <span style="width:${wS}%;background:#d68910" title="Seguimiento: ${s.bands.seguimiento}"></span>
                                <span style="width:${wI}%;background:#c0392b" title="Insuficiente: ${s.bands.insuficiente}"></span>
                              </div>
                              <div class="fp-sub">★ ${s.bands.destacado} · ✓ ${s.bands.adecuado} · ◐ ${s.bands.seguimiento} · ! ${s.bands.insuficiente} · — ${s.bands.sin_dato}</div>
                            </td>
                          </tr>`;
                      })
                      .join("")
                  : `<tr><td colspan="4" class="fp-center fp-muted">El archivo de calificaciones de este corte no incluyó columnas por asignatura.</td></tr>`
              }
            </tbody>
          </table>
        </div>
      </section>
      ${
        isPrivate
          ? `<section class="fp-panel fp-stack">
              <div class="fp-chart-head">
                <h2 class="fp-panel-title" style="margin:0">Mapa de Calor Estudiantil × Asignatura (${filteredHeat.length})</h2>
                <div class="fp-toolbar" style="flex-wrap:wrap">
                  <input id="inpHeatSearch" class="fp-input" value="${esc(state.heatSearch)}" placeholder="Buscar estudiante..." />
                  <select id="selHeatSubj" class="fp-select">
                    <option value="">Prom. General</option>
                    ${subjNames.map((n) => `<option value="${esc(n)}" ${selSubj === n ? "selected" : ""}>${esc(n)}</option>`).join("")}
                  </select>
                  <select id="selHeatBand" class="fp-select">
                    <option value="all" ${state.heatBandFilter === "all" ? "selected" : ""}>Todos los tramos</option>
                    <option value="destacado" ${state.heatBandFilter === "destacado" ? "selected" : ""}>★ Destacado (6,0–7,0)</option>
                    <option value="adecuado" ${state.heatBandFilter === "adecuado" ? "selected" : ""}>✓ Adecuado (5,0–5,9)</option>
                    <option value="seguimiento" ${state.heatBandFilter === "seguimiento" ? "selected" : ""}>◐ Seguimiento (4,0–4,9)</option>
                    <option value="insuficiente" ${state.heatBandFilter === "insuficiente" ? "selected" : ""}>! Insuficiente (1,0–3,9)</option>
                    <option value="sin_dato" ${state.heatBandFilter === "sin_dato" ? "selected" : ""}>— Sin dato</option>
                  </select>
                </div>
              </div>
              <div class="fp-table-wrap">
                <table class="fp-table">
                  <thead>
                    <tr>
                      <th style="width:42px">N°</th>
                      <th>Estudiante</th>
                      <th class="fp-center">Prom.</th>
                      ${subjNames.slice(0, 10).map((sn) => `<th class="fp-center">${esc(sn.slice(0, 11))}</th>`).join("")}
                    </tr>
                  </thead>
                  <tbody>
                    ${filteredHeat
                      .map(
                        (r) => `
                          <tr class="fp-row-clickable" data-open-dossier-key="${esc(r.student_key)}" data-open-dossier-name="${esc(r.name)}">
                            <td class="fp-center fp-muted">${r.n_lista ?? "—"}</td>
                            <td><strong>${esc(r.name)}</strong></td>
                            <td class="fp-center">${renderBandPill(r.grade_band.band, r.grade_band.icon, r.grade === null ? "Sin dato" : fmtNum(r.grade, 1))}</td>
                            ${subjNames
                              .slice(0, 10)
                              .map((sn) => {
                                const c = r.cells[sn];
                                if (!c) return `<td class="fp-center">—</td>`;
                                return `<td class="fp-center" title="${esc(sn)}: ${esc(c.label)}">${renderBandPill(c.band, c.icon, c.value === null ? "—" : fmtNum(c.value, 1))}</td>`;
                              })
                              .join("")}
                          </tr>`
                      )
                      .join("")}
                  </tbody>
                </table>
              </div>
            </section>`
          : `<div class="fp-muted">Mapa de calor nominal oculto en modo ${state.privacyMode === "anonimo" ? "Anónimo" : "Reunión"}.</div>`
      }`;
  } else if (state.analisisSubTab === "matriz" && isPrivate) {
    const mq = state.matrixSearch.trim().toLowerCase();
    const filteredMat = ped.needs_matrix.filter((row) => {
      if (mq && !row.name.toLowerCase().includes(mq)) return false;
      if (state.matrixFilter !== "all") {
        const states = Object.values(row.dimensions).map((d) => d.state);
        if (!states.includes(state.matrixFilter)) return false;
      }
      return true;
    });
    const dimBadge = (d: { state: string; icon: string; label: string; evidence: string }): string => {
      const cls =
        d.state === "ok"
          ? "fp-badge-pos"
          : d.state === "atencion"
          ? "fp-badge-ent"
          : d.state === "apoyo"
          ? "fp-badge-neg"
          : "fp-badge-miss";
      return `
        <div><span class="fp-badge ${cls}">${esc(d.icon)} ${esc(d.label)}</span></div>
        <div class="fp-sub">${esc(d.evidence)}</div>`;
    };
    bodyHtml = `
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Matriz Descriptiva de Necesidades por Dimensión (${filteredMat.length})</h2>
            <div class="fp-sub">Sin puntaje global ni etiquetas deterministas. Las fuentes faltantes quedan explícitamente pendientes y nunca favorables.</div>
          </div>
          <div class="fp-toolbar">
            <input id="inpMatrixSearch" class="fp-input" value="${esc(state.matrixSearch)}" placeholder="Buscar estudiante..." />
            <select id="selMatrixFilter" class="fp-select">
              <option value="all" ${state.matrixFilter === "all" ? "selected" : ""}>Todos</option>
              <option value="apoyo" ${state.matrixFilter === "apoyo" ? "selected" : ""}>! Con apoyo prioritario</option>
              <option value="pendiente" ${state.matrixFilter === "pendiente" ? "selected" : ""}>— Con fuente pendiente</option>
              <option value="ok" ${state.matrixFilter === "ok" ? "selected" : ""}>✓ Con dimensiones favorables</option>
            </select>
          </div>
        </div>
        <div class="fp-table-wrap">
          <table class="fp-table">
            <thead>
              <tr>
                <th style="width:42px">N°</th>
                <th>Estudiante</th>
                <th>Académico</th>
                <th>Asistencia</th>
                <th>Puntualidad</th>
                <th>Convivencia</th>
              </tr>
            </thead>
            <tbody>
              ${filteredMat
                .map(
                  (r) => `
                    <tr class="fp-row-clickable" data-open-dossier-key="${esc(r.student_key)}" data-open-dossier-name="${esc(r.name)}">
                      <td class="fp-center fp-muted">${r.n_lista ?? "—"}</td>
                      <td><strong>${esc(r.name)}</strong></td>
                      <td>${dimBadge(r.dimensions.academico)}</td>
                      <td>${dimBadge(r.dimensions.asistencia)}</td>
                      <td>${dimBadge(r.dimensions.puntualidad)}</td>
                      <td>${dimBadge(r.dimensions.convivencia)}</td>
                    </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </section>`;
  } else if (state.analisisSubTab === "patrones") {
    const pats = ped.attendance_patterns;
    const maxW = Math.max(1, ...pats.weekdays.map((w) => w.count));
    const maxM = Math.max(1, ...pats.months.map((m) => m.count));
    bodyHtml = `
      <div class="fp-stack">
        <div class="fp-grid-2">
          <section class="fp-panel fp-stack">
            <h2 class="fp-panel-title" style="margin:0">Patrones de Inasistencias por Día (${pats.verified_events_count} eventos con fecha)</h2>
            ${
              pats.has_verified_dates
                ? `<div class="fp-dual-bars">
                    ${pats.weekdays
                      .map(
                        (w) => `
                          <div class="fp-h-bar-row">
                            <span class="fp-h-bar-lbl" style="width:78px">${esc(w.day)}</span>
                            <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-navy" style="width:${Math.round((100 * w.count) / maxW)}%"></span></span>
                            <span class="fp-h-bar-val">${w.count}</span>
                          </div>`
                      )
                      .join("")}
                  </div>`
                : `<div class="fp-muted">Sin fechas individuales verificadas de inasistencia en este corte.</div>`
            }
          </section>
          <section class="fp-panel fp-stack">
            <h2 class="fp-panel-title" style="margin:0">Distribución Mensual de Inasistencias</h2>
            ${
              pats.months.length
                ? `<div class="fp-dual-bars">
                    ${pats.months
                      .map(
                        (m) => `
                          <div class="fp-h-bar-row">
                            <span class="fp-h-bar-lbl" style="width:78px">${esc(m.month)}</span>
                            <span class="fp-h-bar-track"><span class="fp-h-bar-fill is-ok" style="width:${Math.round((100 * m.count) / maxM)}%"></span></span>
                            <span class="fp-h-bar-val">${m.count}</span>
                          </div>`
                      )
                      .join("")}
                  </div>`
                : `<div class="fp-muted">Sin registro mensual con fechas verificadas.</div>`
            }
          </section>
        </div>
        <section class="fp-panel fp-stack">
          <h2 class="fp-panel-title" style="margin:0">Patrones de Atrasos por Día/Hora</h2>
          <div class="fp-warn-banner">${esc(ped.tardies_patterns.message)}</div>
        </section>
        ${
          isPrivate
            ? `<section class="fp-panel fp-stack">
                <h2 class="fp-panel-title" style="margin:0">Rachas de Días Hábiles Consecutivos con Inasistencia (${pats.streaks.length})</h2>
                <div class="fp-sub">Calculado exclusivamente desde fechas individuales verificadas. Registro descriptivo sin atribución de intencionalidad.</div>
                ${
                  pats.streaks.length
                    ? `<div class="fp-rec-list">
                        ${pats.streaks
                          .map(
                            (st) => `
                              <div class="fp-rec-card">
                                <div class="fp-rec-head">
                                  <div>
                                    <span class="fp-badge ${st.days >= 3 ? "fp-badge-neg" : "fp-badge-ent"}">${st.days} días hábiles</span>
                                    <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(st.student_key)}" data-open-dossier-name="${esc(st.student_name)}"><strong>${esc(st.student_name)}</strong></button>
                                  </div>
                                  <span class="fp-rec-meta">${esc(st.start_date)} → ${esc(st.end_date)}</span>
                                </div>
                                <div class="fp-sub">Motivos: ${esc(st.motives.join(", ") || "Sin detalle")}</div>
                              </div>`
                          )
                          .join("")}
                      </div>`
                    : `<div class="fp-muted">Sin rachas de 2 o más días hábiles consecutivos registradas.</div>`
                }
              </section>`
            : `<div class="fp-muted">Detalle nominal de rachas oculto en modo ${state.privacyMode === "anonimo" ? "Anónimo" : "Reunión"}.</div>`
        }
      </div>`;
  } else {
    const snaps = dash.history_snapshots || [];
    const students = ped.heatmap_rows || [];
    const recCatLabel = (cat: string): string => {
      const m: Record<string, string> = {
        constancia: "Constancia (Asistencia)",
        puntualidad: "Puntualidad",
        progreso: "Progreso Académico",
        superacion: "Superación en Asistencia",
        seleccion_docente: "Selección Docente",
      };
      return m[cat] || cat;
    };
    bodyHtml = `
      <div class="fp-stack">
        <section class="fp-panel fp-stack">
          <h2 class="fp-panel-title" style="margin:0">Metas Colectivas y Orientación (Curso completo · sin datos nominales)</h2>
          <div class="fp-meta-grid">
            <label class="fp-field"><span>Meta / Actividad</span><input id="inpGoalTitle" class="fp-input" value="${esc(state.goalTitle)}" placeholder="Ej: Superar 90% de asistencia en mayo" /></label>
            <label class="fp-field"><span>Categoría</span>
              <select id="selGoalCat" class="fp-select">
                <option value="meta_colectiva" ${state.goalCat === "meta_colectiva" ? "selected" : ""}>Meta colectiva</option>
                <option value="orientacion" ${state.goalCat === "orientacion" ? "selected" : ""}>Actividad de Orientación</option>
                <option value="celebracion" ${state.goalCat === "celebracion" ? "selected" : ""}>Celebración de logro</option>
              </select>
            </label>
            <label class="fp-field"><span>Objetivo / Criterio</span><input id="inpGoalTarget" class="fp-input" value="${esc(state.goalTarget)}" placeholder="Indicador de seguimiento del curso" /></label>
            <label class="fp-field"><span>Fecha próxima revisión</span><input id="inpGoalDue" class="fp-input" value="${esc(state.goalDue)}" placeholder="DD-MM-AAAA" /></label>
          </div>
          <div class="fp-inline-form">
            <input id="inpGoalPlan" class="fp-input" value="${esc(state.goalPlan)}" placeholder="Plan o secuencia de sesiones de orientación..." />
            <button type="button" id="btnSaveCourseGoal" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar meta</button>
          </div>
          <div class="fp-rec-list">
            ${
              ped.goals.length
                ? ped.goals
                    .map(
                      (g) => `
                        <div class="fp-rec-card">
                          <div class="fp-rec-head">
                            <div>
                              <span class="fp-badge ${g.status === "achieved" ? "fp-badge-pos" : g.status === "closed" ? "fp-badge-miss" : "fp-badge-obs"}">${esc(g.status)}</span>
                              <span class="fp-badge fp-badge-ent">${esc(g.category)}</span>
                              <strong>${esc(g.title)}</strong>
                            </div>
                            <span class="fp-rec-meta">${g.next_review_date ? `Revisión: ${esc(g.next_review_date)}` : ""}</span>
                          </div>
                          ${g.target_description ? `<div class="fp-rec-text">${esc(g.target_description)}</div>` : ""}
                          ${g.activity_plan ? `<div class="fp-sub">Plan: ${esc(g.activity_plan)}</div>` : ""}
                          <div class="fp-toolbar" style="margin-top:6px">
                            ${
                              g.status !== "achieved"
                                ? `<button type="button" class="fp-btn fp-btn-ghost" data-goal-id="${g.id}" data-goal-status="achieved">Marcar lograda</button>`
                                : ""
                            }
                            ${
                              g.status !== "closed"
                                ? `<button type="button" class="fp-btn fp-btn-ghost" data-goal-id="${g.id}" data-goal-status="closed">Cerrar</button>`
                                : ""
                            }
                          </div>
                        </div>`
                    )
                    .join("")
                : `<div class="fp-muted">Sin metas colectivas ni actividades de orientación registradas aún.</div>`
            }
          </div>
        </section>
        ${
          isPrivate
            ? `<section class="fp-panel fp-stack">
                <div class="fp-chart-head">
                  <div>
                    <h2 class="fp-panel-title" style="margin:0">Reconocimiento Estudiantil (con empates completos)</h2>
                    <div class="fp-sub">Progreso y Superación solo se calculan entre cortes del mismo curso, año y familia de período compatible.</div>
                  </div>
                  <div class="fp-toolbar">
                    <select id="selRecogBaseline" class="fp-select">
                      <option value="">Corte base automático</option>
                      ${snaps
                        .filter((s) => s.id !== ped.snapshot_id)
                        .map((s) => `<option value="${s.id}" ${state.recogBaselineId === String(s.id) ? "selected" : ""}>${esc(s.period)} · ${esc(s.cutoff)}</option>`)
                        .join("")}
                    </select>
                    <button type="button" id="btnSuggestRecognitions" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Sugerir reconocimientos</button>
                  </div>
                </div>
                ${
                  state.recogSuggestedResult?.progress_blocked
                    ? `<div class="fp-warn-banner">${esc(state.recogSuggestedResult.progress_blocked_reason || "Cortes incompatibles para progreso.")}</div>`
                    : ""
                }
                <div class="fp-meta-grid">
                  <label class="fp-field"><span>Selección docente — Estudiante</span>
                    <select id="selRecogStudent" class="fp-select">
                      ${students
                        .map((st) => `<option value="${esc(st.student_key)}" ${state.recogStudentKey === st.student_key ? "selected" : ""}>${esc(st.name)}</option>`)
                        .join("")}
                    </select>
                  </label>
                  <label class="fp-field"><span>Categoría</span>
                    <select id="selRecogCat" class="fp-select">
                      <option value="seleccion_docente" ${state.recogCat === "seleccion_docente" ? "selected" : ""}>Selección Docente</option>
                      <option value="constancia" ${state.recogCat === "constancia" ? "selected" : ""}>Constancia</option>
                      <option value="puntualidad" ${state.recogCat === "puntualidad" ? "selected" : ""}>Puntualidad</option>
                      <option value="progreso" ${state.recogCat === "progreso" ? "selected" : ""}>Progreso</option>
                      <option value="superacion" ${state.recogCat === "superacion" ? "selected" : ""}>Superación</option>
                    </select>
                  </label>
                </div>
                <div class="fp-inline-form">
                  <input id="inpRecogBasis" class="fp-input" value="${esc(state.recogBasis)}" placeholder="Fundamento observable del reconocimiento..." />
                  <input id="inpRecogNote" class="fp-input" value="${esc(state.recogNote)}" placeholder="Nota adicional (opcional)" />
                  <button type="button" id="btnSaveRecognition" class="fp-btn" ${state.busy ? "disabled" : ""}>Registrar selección</button>
                </div>
                <div class="fp-rec-list">
                  ${
                    ped.recognitions.length
                      ? ped.recognitions
                          .map(
                            (rc) => `
                              <div class="fp-rec-card">
                                <div class="fp-rec-head">
                                  <div>
                                    <span class="fp-badge ${rc.status === "confirmed" ? "fp-badge-pos" : rc.status === "dismissed" ? "fp-badge-miss" : "fp-badge-obs"}">${esc(rc.status)}</span>
                                    <span class="fp-badge fp-badge-ent">${esc(recCatLabel(rc.category))}</span>
                                    ${rc.tie_group ? `<span class="fp-badge fp-badge-obs">Empate incluido</span>` : ""}
                                    <button type="button" class="fp-link-btn" data-open-dossier-key="${esc(rc.student_key)}" data-open-dossier-name="${esc(rc.student_name)}"><strong>${esc(rc.student_name)}</strong></button>
                                  </div>
                                  <span class="fp-rec-meta">${esc(rc.cutoff || "")}${rc.is_manual ? " · Manual" : " · Sugerido"}</span>
                                </div>
                                <div class="fp-rec-text">${esc(rc.basis_summary)}</div>
                                ${rc.note ? `<div class="fp-sub">${esc(rc.note)}</div>` : ""}
                                <div class="fp-toolbar" style="margin-top:6px">
                                  ${
                                    rc.status !== "confirmed"
                                      ? `<button type="button" class="fp-btn fp-btn-ghost" data-recog-id="${rc.id}" data-recog-status="confirmed">Confirmar</button>`
                                      : ""
                                  }
                                  ${
                                    rc.status !== "dismissed"
                                      ? `<button type="button" class="fp-btn fp-btn-ghost" data-recog-id="${rc.id}" data-recog-status="dismissed">Descartar</button>`
                                      : ""
                                  }
                                </div>
                              </div>`
                          )
                          .join("")
                      : `<div class="fp-muted">Presiona «Sugerir reconocimientos» o registra una selección docente.</div>`
                  }
                </div>
              </section>`
            : `<div class="fp-muted">Listado nominal de reconocimientos oculto en modo ${state.privacyMode === "anonimo" ? "Anónimo" : "Reunión"}.</div>`
        }
      </div>`;
  }

  return `
    <div class="fp-stack">
      <div class="fp-pills" role="tablist">
        ${subTabs
          .map(
            ([k, lbl]) =>
              `<button type="button" class="fp-pill ${state.analisisSubTab === k ? "is-active" : ""}" data-analisis-sub="${k}">${esc(lbl)}</button>`
          )
          .join("")}
      </div>
      ${bodyHtml}
    </div>`;
}

function renderSalidas(dash: DashboardPayload): string {
  const files = dash.existing_files || [];
  const versions = dash.report_versions || [];
  const canCtx = Boolean(state.caps.updateModelContext);
  const canOpen = Boolean(state.caps.openLinks);
  return `
    <div class="fp-stack">
      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Generación de Presentaciones Editables (PPTX)</h2>
            <div class="fp-sub">Cada ejecución crea una subcarpeta con fecha/hora para no sobrescribir versiones previas.</div>
          </div>
          <button type="button" id="btnGenSalidas" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>${ICONS.ppt} Generar ambos PPTX</button>
        </div>

        <label class="fp-field">
          <span>Carpeta privada de salida (local, evitar carpetas compartidas)</span>
          <input id="inpOutDirSalidas" class="fp-input" value="${esc(state.outDirDraft)}" />
        </label>

        <div class="fp-grid-2">
          <div class="fp-audience-card">
            <div class="fp-pill fp-pill-navy">jefatura-interno.pptx</div>
            <p class="fp-sub" style="margin:6px 0 0 0">Incluye oración, indicadores del curso, anotaciones agregadas, rankings con empates y diapositiva de <strong>cobertura para revisión pedagógica</strong>.</p>
          </div>
          <div class="fp-audience-card">
            <div class="fp-pill fp-pill-gold">jefatura-apoderados.pptx</div>
            <p class="fp-sub" style="margin:6px 0 0 0">Lenguaje cercano para familias y diapositiva de cierre <strong>¿Cómo acompañamos al curso?</strong> con compromisos colectivos.</p>
          </div>
        </div>
      </section>

      <section class="fp-panel fp-stack" id="panelTraspasoDocx">
        <div class="fp-chart-head">
          <div>
            <h2 class="fp-panel-title" style="margin:0">Traspaso de Curso Institucional (.docx)</h2>
            <div class="fp-sub">Rellena la plantilla Word oficial usando <strong>solo datos verificados de Lirmi</strong> (matrícula final, retirados, asistencia, evolución, destacados, metas registradas y rendimiento por asignatura), dejando en blanco las secciones sin fuente sin inventar cifras.</div>
          </div>
          <button type="button" id="btnGenTraspasoDocx" class="fp-btn fp-btn-primary" ${state.busy || state.projectorMode ? "disabled" : ""}>Generar Traspaso (.docx)</button>
        </div>
        ${
          state.projectorMode
            ? `<div class="fp-warn-banner">Modo ${state.privacyMode === "anonimo" ? "Anónimo" : "Reunión"} activo: la exportación nominal de Traspaso Word está deshabilitada en pantalla pública.</div>`
            : `<label class="fp-field">
                <span>Plantilla Word personalizada (opcional; vacío = plantilla institucional incluida)</span>
                <input id="inpTraspasoTemplate" class="fp-input" value="${esc(state.traspasoTemplateDraft)}" placeholder="Usar plantilla institucional incluida (Traspaso-de-curso-Plantilla.docx)" />
              </label>`
        }
        ${
          state.traspasoResult
            ? `<div class="fp-diff-box">
                <strong>Último Traspaso generado:</strong> ${esc(state.traspasoResult.filename || "")}
                ${(state.traspasoResult.filled_sections || []).length ? `<div class="fp-sub" style="margin-top:4px"><strong>Completado desde Lirmi:</strong> ${(state.traspasoResult.filled_sections || []).map((s) => esc(s)).join(" · ")}</div>` : ""}
                ${(state.traspasoResult.blank_sections || []).length ? `<div class="fp-sub" style="margin-top:2px"><strong>En blanco (sin fuente Lirmi):</strong> ${(state.traspasoResult.blank_sections || []).map((s) => esc(s)).join(" · ")}</div>` : ""}
              </div>`
            : ""
        }
      </section>

      <section class="fp-panel fp-stack">
        <div class="fp-chart-head">
          <h2 class="fp-panel-title" style="margin:0">Archivos encontrados en carpeta (${files.length})</h2>
          ${canCtx && files.length ? `<button type="button" id="btnAttachSalidas" class="fp-btn fp-btn-ghost">${ICONS.sparkles} Adjuntar últimas rutas al chat</button>` : ""}
        </div>
        <div class="fp-files-list">
          ${
            files.length
              ? files
                  .map(
                    (f) => `
                      <div class="fp-file-row">
                        <div>
                          <div class="fp-file-name">${esc(f.name)}</div>
                          <div class="fp-sub">${esc(f.audience || "Informe")} · ${esc(f.size_kb)} KB · ${esc(f.modified || "")}</div>
                        </div>
                        <div class="fp-controls">
                          ${canOpen ? `<button type="button" class="fp-btn fp-btn-ghost" data-open-uri="${esc(f.uri)}">${ICONS.external} Abrir</button>` : ""}
                          <button type="button" class="fp-btn fp-btn-ghost" data-copy-path="${esc(f.path)}">Copiar ruta</button>
                        </div>
                      </div>`
                  )
                  .join("")
              : `<div class="fp-muted">No hay archivos .pptx o .docx aún en esta carpeta. Pulsa «Generar ambos PPTX» o «Generar Traspaso (.docx)».</div>`
          }
        </div>
      </section>

      <section class="fp-panel fp-stack">
        <h2 class="fp-panel-title" style="margin:0">Registro de Versiones Exportadas (${versions.length})</h2>
        <div class="fp-files-list">
          ${
            versions.length
              ? versions
                  .slice(0, 12)
                  .map(
                    (v) => `
                      <div class="fp-file-row">
                        <div>
                          <div class="fp-file-name">${esc(v.course)} · ${esc(v.period)} · Corte ${esc(v.cutoff)}</div>
                          <div class="fp-sub">
                            ${esc(v.created_at)}
                            ${v.snapshot_id ? ` · Corte SQLite #${v.snapshot_id}` : ""}
                            ${v.is_meeting_ref ? ` · <strong>${esc(v.meeting_label || "Referencia reunión")}</strong>` : ""}
                            ${v.had_manual_edits ? ` · Con ajustes manuales` : ""}
                          </div>
                        </div>
                        <span class="fp-pill fp-pill-navy">${v.files.length} archivo(s)</span>
                      </div>`
                  )
                  .join("")
              : `<div class="fp-muted">Sin historial de exportaciones registradas todavía.</div>`
          }
        </div>
      </section>
    </div>
  `;
}

function renderModals(dash: DashboardPayload | null, rep: ReportData | null): string {
  if (!state.activeModal) return "";

  if (state.activeModal === "pre_export" && rep && dash) {
    const rd = dash.export_readiness;
    const blocking = rd?.blocking || [];
    const critical = rd?.critical || [];
    const unoverridable = Boolean(rd?.unoverridable_critical);
    const warnings = rd?.warnings || [];
    const diffs = rd?.draft_diffs || [];
    const canProceed = !blocking.length && !unoverridable && (!critical.length || state.allowCriticalExport);

    return `
      <div class="fp-modal-backdrop" id="fpModalBackdrop">
        <div class="fp-modal" role="dialog" aria-modal="true" aria-label="Revisión previa a la exportación">
          <div class="fp-modal-head">
            <h2 class="fp-modal-title">Revisión previa antes de generar PPTX</h2>
            <button type="button" id="btnCloseModal" class="fp-btn fp-btn-ghost">Cerrar</button>
          </div>
          <div class="fp-rec-card">
            <div><strong>Destinatarios:</strong> ${state.anonymousExport ? `<code>jefatura-anonima.pptx</code> (solo agregados, cero nombres)` : `<code>jefatura-interno.pptx</code> (equipo interno) y <code>jefatura-apoderados.pptx</code> (familias)`}</div>
            <div><strong>Curso y período:</strong> ${esc(rep.course)} · ${esc(rep.period)} · Corte ${esc(rep.cutoff)}</div>
            <div><strong>Nómina:</strong> ${rep.students.length} estudiante(s) · Origen: ${esc(dash.source_label)}</div>
            <label style="display:flex;align-items:center;gap:6px;margin-top:8px;font-weight:600">
              <input type="checkbox" id="chkAnonymousExport" ${state.anonymousExport ? "checked" : ""} />
              Exportar versión anónima (cero nombres e identificadores en la presentación)
            </label>
          </div>
          ${
            diffs.length
              ? `<div class="fp-diff-box"><strong>Cambios manuales incluidos:</strong><ul>${diffs.map((d) => `<li>${esc(d)}</li>`).join("")}</ul></div>`
              : ""
          }
          ${
            blocking.length
              ? `<div class="fp-warn-critical"><strong>Bloqueado:</strong><ul>${blocking.map((b) => `<li>${esc(b)}</li>`).join("")}</ul></div>`
              : ""
          }
          ${
            critical.length
              ? `<div class="fp-warn-critical">
                  <strong>Discrepancia crítica detectada:</strong>
                  <ul>${critical.map((c) => `<li>${esc(c)}</li>`).join("")}</ul>
                  ${
                    unoverridable
                      ? `<div class="fp-sub" style="margin-top:6px"><strong>Exportación bloqueada:</strong> No se permite exportar datos de otro curso, año o período incluso como borrador.</div>`
                      : `<label style="display:flex;align-items:center;gap:6px;margin-top:8px;font-weight:650">
                          <input type="checkbox" id="chkAllowCriticalExport" ${state.allowCriticalExport ? "checked" : ""} />
                          Confirmo que revisé los datos y quiero exportar como borrador explícito
                        </label>`
                  }
                </div>`
              : ""
          }
          ${
            warnings.length
              ? `<div class="fp-warn-banner"><strong>Fuentes o avisos pendientes (${warnings.length}):</strong><ul>${warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>`
              : `<div class="fp-diff-box"><strong>Verificación limpia:</strong> Todas las comprobaciones básicas están completas.</div>`
          }
          <div class="fp-modal-foot">
            <button type="button" id="btnCancelModal" class="fp-btn">Cancelar</button>
            <button type="button" id="btnConfirmGeneratePpts" class="fp-btn fp-btn-primary" ${!canProceed || state.busy ? "disabled" : ""}>${ICONS.ppt} ${critical.length || warnings.length ? "Exportar borrador PPTX" : "Confirmar y generar PPTX"}</button>
          </div>
        </div>
      </div>`;
  }

  if (state.activeModal === "config") {
    return `
      <div class="fp-modal-backdrop" id="fpModalBackdrop">
        <div class="fp-modal" role="dialog" aria-modal="true" aria-label="Configuración institucional y calendario">
          <div class="fp-modal-head">
            <h2 class="fp-modal-title">Configuración institucional y calendario</h2>
            <button type="button" id="btnCloseModal" class="fp-btn fp-btn-ghost">Cerrar</button>
          </div>
          <div class="fp-meta-grid">
            <label class="fp-field"><span>Establecimiento</span><input id="inpCfgSchoolName" class="fp-input" value="${esc(state.cfgSchoolName)}" /></label>
            <label class="fp-field"><span>Año escolar</span><input id="inpCfgYear" type="number" min="2020" max="2100" class="fp-input" value="${esc(state.cfgYear)}" /></label>
          </div>
          <label class="fp-field">
            <span>Curso de jefatura predeterminado (opcional)</span>
            <select id="selCfgDefaultCourse" class="fp-select">
              <option value="">-- Preguntar siempre --</option>
              ${(dash?.courses_catalog || [])
                .map((c) => `<option value="${esc(c.name)}" ${c.name === state.cfgDefaultCourse ? "selected" : ""}>${esc(c.name)}</option>`)
                .join("")}
            </select>
          </label>
          <div class="fp-meta-grid">
            <label class="fp-field"><span>Inicio 1° Semestre</span><input id="inpCfgS1Start" class="fp-input" value="${esc(state.cfgS1Start)}" /></label>
            <label class="fp-field"><span>Cierre 1° Semestre</span><input id="inpCfgS1End" class="fp-input" value="${esc(state.cfgS1End)}" /></label>
            <label class="fp-field"><span>Inicio 2° Semestre</span><input id="inpCfgS2Start" class="fp-input" value="${esc(state.cfgS2Start)}" /></label>
            <label class="fp-field"><span>Cierre 2° Semestre / Año</span><input id="inpCfgS2End" class="fp-input" value="${esc(state.cfgS2End)}" /></label>
          </div>
          <label class="fp-field">
            <span>Bloqueo automático por inactividad (minutos, 0 = desactivado)</span>
            <input id="inpCfgInactivity" type="number" min="0" max="120" class="fp-input" value="${esc(state.cfgInactivityMin)}" />
          </label>
          <div class="fp-modal-foot">
            <button type="button" id="btnCancelModal" class="fp-btn">Cancelar</button>
            <button type="button" id="btnSaveSchoolConfig" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar configuración</button>
          </div>
        </div>
      </div>`;
  }

  if (state.activeModal === "clear") {
    const dlCount = dash?.downloads_count ?? 0;
    const hasEdits = Boolean(dash?.has_manual_edits);
    const hasBak = Boolean(dash?.has_backup);
    return `
      <div class="fp-modal-backdrop" id="fpModalBackdrop">
        <div class="fp-modal" role="dialog" aria-modal="true" aria-label="Limpieza selectiva de datos locales">
          <div class="fp-modal-head">
            <h2 class="fp-modal-title">Limpieza selectiva de datos locales</h2>
            <button type="button" id="btnCloseModal" class="fp-btn fp-btn-ghost">Cerrar</button>
          </div>
          <div class="fp-sub">Tus presentaciones PPTX guardadas en <code>${esc(dash?.out_dir || "")}</code> <strong>no</strong> se eliminan con estas opciones.</div>
          <div class="fp-popover-actions-col">
            ${
              hasEdits
                ? `<button type="button" class="fp-btn" data-clear-scope="draft_only">Solo descartar ajustes manuales y volver al corte oficial</button>`
                : ""
            }
            <button type="button" class="fp-btn" data-clear-scope="downloads">Borrar descargas Excel temporales (${dlCount} archivo(s)) manteniendo el panel actual</button>
            <button type="button" class="fp-btn" data-clear-scope="session">Limpiar sesión actual (nómina y detalles en pantalla)</button>
            ${
              hasBak
                ? `<button type="button" class="fp-btn" data-clear-scope="backup">Eliminar respaldo del corte anterior</button>`
                : ""
            }
            <button type="button" class="fp-btn fp-btn-ghost" style="color:var(--fp-coral)" data-clear-scope="all">Limpiar todo (sesión + descargas + respaldo)</button>
          </div>
          <div class="fp-modal-foot">
            <button type="button" id="btnCancelModal" class="fp-btn">Cancelar</button>
          </div>
        </div>
      </div>`;
  }

  if (state.activeModal === "dossier" && state.dossier) {
    const d = state.dossier;
    const lat = d.latest;
    return `
      <div class="fp-modal-backdrop" id="fpModalBackdrop">
        <div class="fp-modal" style="width:min(820px,100%)" role="dialog" aria-modal="true" aria-label="Ficha Integral del Estudiante">
          <div class="fp-modal-head">
            <div>
              <h2 class="fp-modal-title">${esc(d.student.name)}</h2>
              <div class="fp-sub">${esc(d.student.course)} (${d.student.school_year ?? "—"}) · N° lista: ${d.student.n_lista ?? "—"} · ${d.history.length} corte(s) en historial</div>
            </div>
            <button type="button" id="btnCloseModal" class="fp-btn fp-btn-ghost">Cerrar</button>
          </div>
          ${
            lat
              ? `<div class="fp-kpi-4">
                  <div class="fp-panel"><div class="fp-stat-lbl">Promedio (${esc(lat.cutoff)})</div><div class="fp-stat-val">${esc(fmtNum(lat.grade))}</div></div>
                  <div class="fp-panel"><div class="fp-stat-lbl">Asistencia oficial</div><div class="fp-stat-val">${lat.attendance === null ? "—" : fmtNum(lat.attendance, 1) + "%"}</div><div class="fp-stat-sub">${lat.attendance_with_justified != null ? `+Justif: ${fmtNum(lat.attendance_with_justified, 1)}%` : ""}</div></div>
                  <div class="fp-panel"><div class="fp-stat-lbl">Convivencia</div><div class="fp-stat-val">${lat.positive === null ? "—" : `+${lat.positive} / -${lat.negative ?? 0}`}</div><div class="fp-stat-sub">${lat.interviews ?? 0} entr · ${lat.observations ?? 0} obs</div></div>
                  <div class="fp-panel"><div class="fp-stat-lbl">Atrasos / Riesgo</div><div class="fp-stat-val">${lat.tardies === null ? "—" : lat.tardies}</div><div class="fp-stat-sub">${esc(lat.risk_alert || "Sin alerta oficial")}</div></div>
                </div>`
              : ""
          }
          ${
            d.subjects_evolution.length
              ? `<div class="fp-stack">
                  <div class="fp-stat-lbl">Evolución por asignatura a través de los cortes</div>
                  <div class="fp-table-wrap" style="max-height:220px">
                    <table class="fp-table">
                      <thead>
                        <tr>
                          <th>Asignatura</th>
                          ${d.history.map((h) => `<th class="fp-right">${esc(h.cutoff)}<div class="fp-sub" style="color:inherit;opacity:0.8">${esc(h.period)}</div></th>`).join("")}
                        </tr>
                      </thead>
                      <tbody>
                        ${d.subjects_evolution
                          .map(
                            (row) => `
                              <tr>
                                <td><strong>${esc(row.subject.replace(/^\(\*\*\)\s*/, ""))}</strong></td>
                                ${row.values
                                  .map((v) => {
                                    const isLow = typeof v.value === "number" && v.value < 4.0;
                                    return `<td class="fp-right fp-num ${isLow ? "fp-pct-low" : ""}">${esc(v.value ?? "—")}</td>`;
                                  })
                                  .join("")}
                              </tr>`
                          )
                          .join("")}
                      </tbody>
                    </table>
                  </div>
                </div>`
              : ""
          }
          ${
            (d.alerts?.length || d.interviews?.length || d.commitments?.length || d.referrals?.length || true)
              ? `<div class="fp-stack">
                  <div class="fp-toolbar" style="justify-content:space-between">
                    <div class="fp-stat-lbl">Jefatura activa local (separada de registros oficiales de Lirmi)</div>
                    <div class="fp-toolbar">
                      <button type="button" id="btnDossierNewInterview" class="fp-btn fp-btn-ghost">+ Preparar entrevista</button>
                      <button type="button" id="btnDossierNewCommitment" class="fp-btn fp-btn-ghost">+ Asignar compromiso</button>
                      <button type="button" id="btnDossierNewReferral" class="fp-btn fp-btn-ghost">+ Nueva derivación</button>
                    </div>
                  </div>
                  ${
                    state.dossierForm === "interview"
                      ? `<div class="fp-panel fp-stack">
                          <strong>Preparar entrevista (registro local)</strong>
                          <div class="fp-grid-2">
                            <input type="text" id="inpIvDate" class="fp-input" placeholder="Fecha DD-MM-YYYY" value="${esc(state.ivDate)}" />
                            <input type="text" id="inpIvResp" class="fp-input" placeholder="Responsable" value="${esc(state.ivResp)}" />
                            <input type="text" id="inpIvPart" class="fp-input" placeholder="Participantes (Apoderado / Estudiante)" value="${esc(state.ivPart)}" />
                            <input type="text" id="inpIvNextRev" class="fp-input" placeholder="Próxima revisión (opcional DD-MM-YYYY)" value="${esc(state.ivNextRev)}" />
                          </div>
                          <input type="text" id="inpIvTopic" class="fp-input" placeholder="Tema / objetivo de la entrevista..." value="${esc(state.ivTopic)}" />
                          ${
                            d.timeline.length
                              ? `<select id="selIvRef" class="fp-select">
                                  <option value="">Sin evento Lirmi referenciado</option>
                                  ${d.timeline
                                    .filter((ev) => ev.event_ref)
                                    .slice(0, 25)
                                    .map((ev) => `<option value="${esc(ev.event_ref)}" ${state.ivRef === ev.event_ref ? "selected" : ""}>[${esc(ev.date)}] ${esc(ev.title)}</option>`)
                                    .join("")}
                                </select>`
                              : ""
                          }
                          <textarea id="inpIvNotes" class="fp-textarea" style="min-height:60px" placeholder="Pauta o notas locales privadas...">${esc(state.ivNotes)}</textarea>
                          <div class="fp-toolbar">
                            <button type="button" id="btnHoySaveInterview" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar entrevista</button>
                            <button type="button" id="btnDossierCancelForm" class="fp-btn">Cancelar</button>
                          </div>
                        </div>`
                      : state.dossierForm === "commitment"
                        ? `<div class="fp-panel fp-stack">
                            <strong>Asignar compromiso (visible en Agenda)</strong>
                            <div class="fp-grid-2">
                              <input type="text" id="inpCmResp" class="fp-input" placeholder="Responsable" value="${esc(state.cmResp)}" />
                              <input type="text" id="inpCmDue" class="fp-input" placeholder="Plazo DD-MM-YYYY" value="${esc(state.cmDue)}" />
                              <input type="text" id="inpCmNextRev" class="fp-input" placeholder="Próxima revisión DD-MM-YYYY" value="${esc(state.cmNextRev)}" />
                              <select id="selCmAlert" class="fp-select">
                                <option value="">Sin alerta asociada</option>
                                ${(d.alerts || [])
                                  .filter((a) => ["open", "reviewed", "snoozed"].includes(a.status))
                                  .map((a) => `<option value="${a.id}" ${state.cmAlertId === a.id ? "selected" : ""}>Alerta #${a.id}: ${esc(a.dimension)}</option>`)
                                  .join("")}
                              </select>
                            </div>
                            <input type="text" id="inpCmAction" class="fp-input" placeholder="Compromiso concreto acordado..." value="${esc(state.cmAction)}" />
                            <div class="fp-toolbar">
                              <button type="button" id="btnHoySaveCommitment" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar compromiso</button>
                              <button type="button" id="btnDossierCancelForm" class="fp-btn">Cancelar</button>
                            </div>
                          </div>`
                        : state.dossierForm === "referral"
                          ? `<div class="fp-panel fp-stack">
                              <strong>Registrar derivación interna</strong>
                              <div class="fp-grid-2">
                                <input type="text" id="inpRfArea" class="fp-input" placeholder="Área (Convivencia, PIE, Psicología...)" value="${esc(state.rfArea)}" />
                                <input type="text" id="inpRfNextRev" class="fp-input" placeholder="Próxima revisión DD-MM-YYYY" value="${esc(state.rfNextRev)}" />
                              </div>
                              <input type="text" id="inpRfReason" class="fp-input" placeholder="Resumen del motivo de derivación..." value="${esc(state.rfReason)}" />
                              <div class="fp-toolbar">
                                <button type="button" id="btnHoySaveReferral" class="fp-btn fp-btn-primary" ${state.busy ? "disabled" : ""}>Guardar derivación</button>
                                <button type="button" id="btnDossierCancelForm" class="fp-btn">Cancelar</button>
                              </div>
                            </div>`
                          : ""
                  }
                  ${
                    d.alerts?.length
                      ? `<div class="fp-rec-list" style="max-height:150px">
                          ${d.alerts
                            .map(
                              (a) => `
                                <div class="fp-rec-card">
                                  <div class="fp-rec-head">
                                    <div>${alertSeverityBadge(a.severity)} ${alertStatusBadge(a.status)} <strong>${esc(a.dimension)}</strong></div>
                                    <span class="fp-rec-meta">${esc(a.period)}</span>
                                  </div>
                                  <div class="fp-rec-text">${esc(a.evidence)}</div>
                                  <div class="fp-toolbar" style="margin-top:4px">
                                    ${
                                      ["open", "reviewed", "snoozed"].includes(a.status)
                                        ? `<button type="button" class="fp-btn fp-btn-ghost" data-alert-action="review" data-alert-id="${a.id}">Revisar</button>
                                           <button type="button" class="fp-btn fp-btn-ghost" data-alert-action="snooze" data-alert-id="${a.id}">Posponer +7d</button>
                                           <button type="button" class="fp-btn fp-btn-ghost" data-alert-dismiss-open="${a.id}">Descartar...</button>`
                                        : `<button type="button" class="fp-btn fp-btn-ghost" data-alert-action="reopen" data-alert-id="${a.id}">Reabrir</button>`
                                    }
                                  </div>
                                  ${
                                    state.alertDismissId === a.id
                                      ? `<div class="fp-toolbar" style="margin-top:6px">
                                          <input type="text" id="inpAlertDismissReason" class="fp-input" style="flex:1" placeholder="Motivo obligatorio..." value="${esc(state.alertDismissReason)}" />
                                          <button type="button" id="btnConfirmAlertDismiss" class="fp-btn fp-btn-primary" data-alert-id="${a.id}">Descartar</button>
                                          <button type="button" id="btnCancelAlertDismiss" class="fp-btn">Cancelar</button>
                                        </div>`
                                      : ""
                                  }
                                </div>`
                            )
                            .join("")}
                        </div>`
                      : ""
                  }
                  ${
                    d.commitments?.length
                      ? `<div class="fp-rec-list" style="max-height:150px">
                          ${d.commitments
                            .map(
                              (c) => `
                                <div class="fp-rec-card">
                                  <div class="fp-rec-head">
                                    <div><span class="fp-badge ${c.status === "fulfilled" ? "fp-badge-pos" : c.status === "not_fulfilled" ? "fp-badge-neg" : "fp-badge-risk"}">Compromiso: ${esc(c.status)}</span></div>
                                    <span class="fp-rec-meta">Plazo ${esc(c.due_date)} · ${esc(c.responsible)}</span>
                                  </div>
                                  <div class="fp-rec-text">${esc(c.action_text)}</div>
                                  ${c.outcome_note ? `<div class="fp-sub">Resultado: ${esc(c.outcome_note)}${c.outcome_snapshot_id ? ` (Corte #${c.outcome_snapshot_id})` : ""}</div>` : ""}
                                  <div class="fp-toolbar" style="margin-top:4px">
                                    <button type="button" class="fp-btn fp-btn-ghost" data-open-outcome="${c.id}">Registrar resultado</button>
                                  </div>
                                  ${
                                    state.outcomeCommitId === c.id
                                      ? `<div class="fp-toolbar" style="margin-top:6px">
                                          <select id="selOutcomeStatus" class="fp-select">
                                            <option value="in_progress" ${state.outcomeStatus === "in_progress" ? "selected" : ""}>En progreso</option>
                                            <option value="fulfilled" ${state.outcomeStatus === "fulfilled" ? "selected" : ""}>Cumplido</option>
                                            <option value="partial" ${state.outcomeStatus === "partial" ? "selected" : ""}>Parcial</option>
                                            <option value="not_fulfilled" ${state.outcomeStatus === "not_fulfilled" ? "selected" : ""}>No cumplido</option>
                                          </select>
                                          <input type="text" id="inpOutcomeNote" class="fp-input" style="flex:1" placeholder="Resultado observado..." value="${esc(state.outcomeNote)}" />
                                          <button type="button" id="btnSaveOutcome" class="fp-btn fp-btn-primary" data-commit-id="${c.id}">Guardar</button>
                                          <button type="button" id="btnCancelOutcome" class="fp-btn">Cancelar</button>
                                        </div>`
                                      : ""
                                  }
                                </div>`
                            )
                            .join("")}
                        </div>`
                      : ""
                  }
                  ${
                    d.interviews?.length || d.referrals?.length
                      ? `<div class="fp-rec-list" style="max-height:130px">
                          ${(d.interviews || [])
                            .map(
                              (iv) => `
                                <div class="fp-rec-card">
                                  <div class="fp-rec-head">
                                    <div><span class="fp-badge fp-badge-obs">Entrevista local</span> <strong>${esc(iv.topic)}</strong></div>
                                    <span class="fp-rec-meta">${esc(iv.interview_date)} · ${esc(iv.responsible)}</span>
                                  </div>
                                  ${iv.notes_local ? `<div class="fp-rec-text">${esc(iv.notes_local)}</div>` : ""}
                                </div>`
                            )
                            .join("")}
                          ${(d.referrals || [])
                            .map(
                              (rf) => `
                                <div class="fp-rec-card">
                                  <div class="fp-rec-head">
                                    <div><span class="fp-badge fp-badge-obs">Derivación: ${esc(rf.target_area)}</span> (${esc(rf.status)})</div>
                                    <span class="fp-rec-meta">${esc(rf.referral_date)}</span>
                                  </div>
                                  <div class="fp-rec-text">${esc(rf.reason_summary)}</div>
                                </div>`
                            )
                            .join("")}
                        </div>`
                      : ""
                  }
                </div>`
              : ""
          }
          ${
            d.timeline.length
              ? `<div class="fp-stack">
                  <div class="fp-stat-lbl">Línea de tiempo oficial Lirmi (convivencia, entrevistas e inasistencias: ${d.timeline.length})</div>
                  <div class="fp-rec-list" style="max-height:240px">
                    ${d.timeline
                      .slice(0, 60)
                      .map(
                        (ev) => `
                          <div class="fp-rec-card">
                            <div class="fp-rec-head">
                              <div>${ev.kind === "absence" ? `<span class="fp-badge fp-badge-obs">Inasistencia</span>` : renderKindBadge(ev.category, ev.title)} <strong>${esc(ev.title)}</strong></div>
                              <span class="fp-rec-meta">${esc(ev.date)}${ev.author ? ` · ${esc(ev.author)}` : ""}</span>
                            </div>
                            ${ev.detail ? `<div class="fp-rec-text">${esc(ev.detail)}</div>` : ""}
                            ${ev.agreements ? `<div class="fp-rec-meta"><strong>Acuerdos:</strong> ${esc(ev.agreements)}</div>` : ""}
                          </div>`
                      )
                      .join("")}
                  </div>
                </div>`
              : `<div class="fp-muted">Sin eventos individuales registrados en la línea de tiempo.</div>`
          }
          <div class="fp-modal-foot">
            <button type="button" id="btnCancelModal" class="fp-btn">Cerrar</button>
          </div>
        </div>
      </div>`;
  }

  return "";
}

function render(): void {
  const root = document.getElementById("app");
  if (!root) return;

  if (state.locked) {
    root.innerHTML = `
      <div class="fp-shell">
        <div class="fp-lock-card">
          ${SHIELD_SVG}
          <h2 class="fp-title">Centro Jefatura bloqueado por inactividad</h2>
          <p class="fp-sub">Las nóminas e incidentes de estudiantes están ocultos mientras el panel está inactivo.</p>
          <button type="button" id="btnUnlockApp" class="fp-btn fp-btn-primary">Reanudar sesión</button>
        </div>
      </div>`;
    document.getElementById("btnUnlockApp")?.addEventListener("click", () => {
      state.locked = false;
      resetInactivityTimer();
      render();
    });
    return;
  }

  const dash = state.dash;
  const rep = state.draft || dash?.report || null;
  const st = dash?.stats || null;
  const details = dash?.details || null;
  const fileCount = dash?.existing_files?.length || 0;
  const schoolTitle = dash?.school_config?.school_name || state.cfgSchoolName || "Colegio Santa María";

  const syncPopover =
    state.openPopover === "sync"
      ? `<div id="syncPopover" class="fp-popover fp-popover-wide" role="dialog" aria-label="Sincronizar con Lirmi">
          <div class="fp-popover-title">Sincronizar con Lirmi (Solo lectura)</div>
          <label class="fp-field">
            <span>Curso de jefatura</span>
            <select id="selSyncCourse" class="fp-select">${renderCourseSelectOptions()}</select>
          </label>
          <label class="fp-field">
            <span>Período</span>
            <select id="selSyncPeriod" class="fp-select">${renderPeriodOptions(state.syncPeriod)}</select>
          </label>
          <div class="fp-inline-form">
            <label class="fp-field" style="flex:1">
              <span>Desde (Asist/Anot)</span>
              <input id="inpSyncStart" class="fp-input" value="${esc(state.syncStartDate)}" />
            </label>
            <label class="fp-field" style="flex:1">
              <span>Corte</span>
              <input id="inpSyncCutoff" class="fp-input" value="${esc(state.syncCutoff)}" />
            </label>
          </div>
          <button type="button" id="btnFastSyncCdp" class="fp-btn fp-btn-primary" style="width:100%" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Sincronizar rápido (CDP)</button>
          <button type="button" id="btnLaunchChrome" class="fp-btn" style="width:100%" ${state.busy ? "disabled" : ""}>${ICONS.globe} Abrir Chrome Lirmi</button>
          ${
            state.caps.message
              ? `<button type="button" id="btnSyncBrowser" class="fp-btn fp-btn-ghost" style="width:100%" ${state.busy ? "disabled" : ""}>${ICONS.sparkles} Sincronizar vía Navegador IA</button>`
              : ""
          }
          <div class="fp-divider"></div>
          <label class="fp-field">
            <span>O reprocesar carpeta de exportaciones (.xls/.xlsx/.csv)</span>
            <div class="fp-inline-form">
              <input id="inpSyncFolder" class="fp-input" value="${esc(state.syncFolderDraft)}" placeholder="Ej: D:\\Lirmi_Jefatura" />
              <button type="button" id="btnSyncFolder" class="fp-btn" ${state.busy ? "disabled" : ""}>Importar</button>
            </div>
          </label>
        </div>`
      : "";

  const loadPopover =
    state.openPopover === "load"
      ? `<div id="loadPopover" class="fp-popover fp-popover-wide" role="dialog" aria-label="Cargar o limpiar datos">
          <div class="fp-popover-title">JSON / Pruebas / Privacidad</div>
          <div class="fp-popover-actions-col">
            <label class="fp-btn" style="width:100%" for="inpPopoverFile">${ICONS.upload} Seleccionar archivo .json</label>
            <input id="inpPopoverFile" type="file" accept=".json,application/json" style="display:none" />
            <button type="button" id="btnPopoverDemo" class="fp-btn" style="width:100%">${ICONS.sparkles} Cargar ejemplo ficticio</button>
          </div>
          <div class="fp-divider"></div>
          <label class="fp-field">
            <span>O pegar JSON validado</span>
            <textarea id="txtJsonPaste" rows="3" class="fp-textarea" placeholder='{"course":"6° básico",...}'>${esc(state.jsonPasteDraft)}</textarea>
          </label>
          <div class="fp-popover-actions">
            <button type="button" id="btnOpenClearModal" class="fp-btn fp-btn-ghost">${ICONS.trash} Limpiar...</button>
            <button type="button" id="btnApplyJsonPaste" class="fp-btn fp-btn-primary">Cargar JSON</button>
          </div>
        </div>`
      : "";

  const filesPopover =
    state.openPopover === "files"
      ? `<div id="filesPopover" class="fp-popover fp-popover-wide" role="dialog" aria-label="Carpeta de salida y archivos">
          <div class="fp-popover-title">Salidas PPTX (${fileCount})</div>
          <label class="fp-field">
            <span>Carpeta destino</span>
            <input id="inpPopoverOutDir" class="fp-input" value="${esc(state.outDirDraft)}" />
          </label>
          <div class="fp-popover-actions">
            <button type="button" id="btnRefreshFiles" class="fp-btn fp-btn-ghost">Actualizar</button>
            <button type="button" id="btnPopoverGenerate" class="fp-btn fp-btn-primary" ${!rep || state.busy ? "disabled" : ""}>Generar PPTX</button>
          </div>
        </div>`
      : "";

  const upd = state.updateInfo;
  const curVer = dash?.app_version || "1.0.1";
  const repoSlug = upd?.repo || dash?.github_repo || "Chyszer1/centro-jefatura";
  const lastSt = upd?.last_update_status || dash?.last_update_status;
  const hasRb = upd?.has_rollback ?? dash?.has_rollback;
  const rbVer = upd?.rollback_version || dash?.rollback_version || "";
  const canSelf = upd?.self_update_supported ?? dash?.self_update_supported;

  const updatePopover =
    state.openPopover === "update"
      ? `<div id="updatePopover" class="fp-popover fp-popover-wide" role="dialog" aria-label="Actualizaciones de Centro Jefatura">
          <div class="fp-popover-title">Actualizaciones · v${esc(curVer)}</div>
          <div class="fp-sub">Repositorio: <code>${esc(repoSlug)}</code></div>
          ${
            lastSt
              ? `<div class="fp-sub">${lastSt.ok ? "Última actualización correcta" : "Último intento fallido"} (${esc(lastSt.action || "update")} → v${esc(lastSt.version || "")}${lastSt.error ? ` · ${esc(lastSt.error)}` : ""})</div>`
              : ""
          }
          ${
            upd
              ? `<div class="fp-rec-card" style="padding:9px 11px">
                  <div class="fp-rec-head">
                    <strong>${upd.update_available ? `Disponible: v${esc(upd.latest_version)}` : `Al día (v${esc(upd.current_version)})`}</strong>
                    ${upd.update_available ? `<span class="fp-badge fp-badge-pos">Nueva</span>` : `<span class="fp-badge fp-badge-obs">Actual</span>`}
                  </div>
                  ${upd.release_notes ? `<div class="fp-rec-text" style="max-height:110px;overflow:auto">${esc(upd.release_notes)}</div>` : ""}
                </div>`
              : `<div class="fp-sub">Consulta GitHub Releases para verificar si hay una versión más reciente.</div>`
          }
          <div class="fp-popover-actions-col">
            <button type="button" id="btnCheckUpdates" class="fp-btn fp-btn-primary" style="width:100%" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Buscar actualizaciones</button>
            ${
              upd?.update_available && canSelf
                ? `<button type="button" id="btnApplyUpdate" class="fp-btn" style="width:100%;border-color:var(--fp-success);color:var(--fp-success)" ${state.busy ? "disabled" : ""}>Actualizar ahora (v${esc(upd.latest_version)})</button>`
                : ""
            }
            ${
              upd?.exe_url || upd?.html_url
                ? `<button type="button" id="btnOpenReleaseUrl" class="fp-btn" style="width:100%" data-release-url="${esc(upd.exe_url || upd.html_url || "")}">${ICONS.external} ${upd.exe_url ? "Descargar instalador .exe" : "Abrir GitHub Releases"}</button>`
                : `<button type="button" id="btnOpenReleaseUrl" class="fp-btn" style="width:100%" data-release-url="${esc(`https://github.com/${repoSlug}/releases`)}">${ICONS.external} Abrir GitHub Releases</button>`
            }
            ${
              hasRb && canSelf
                ? `<button type="button" id="btnRollbackUpdate" class="fp-btn fp-btn-ghost" style="width:100%" ${state.busy ? "disabled" : ""}>Restaurar versión anterior (v${esc(rbVer)})</button>`
                : ""
            }
          </div>
        </div>`
      : "";

  const projPrivateTabs: TabKey[] =
    state.privacyMode === "anonimo"
      ? ["hoy", "estudiantes", "anotaciones", "atrasos", "historial", "nomina", "rankings"]
      : ["hoy", "estudiantes", "anotaciones", "atrasos", "historial", "nomina"];
  if (state.projectorMode && projPrivateTabs.includes(state.tab)) {
    state.tab = "resumen";
  }

  let mainHtml = "";
  if (!dash) {
    mainHtml = `<section class="fp-panel fp-muted">Conectando con Centro Jefatura CSM...</section>`;
  } else if (!dash.has_data || !rep || !st) {
    mainHtml = renderOnboarding();
  } else {
    mainHtml = renderSummaryStrip(rep, st, details);
    if (state.projectorMode) {
      mainHtml += `
        <div class="fp-projector-bar">
          <span>${
            state.privacyMode === "anonimo"
              ? "Modo Anónimo activo: cero nombres, rankings nominales ni fichas visibles en pantalla."
              : "Modo Reunión (Proyector) activo: fichas individuales, anotaciones y atrasos nominales ocultos."
          }</span>
          <button type="button" id="btnExitProjector" class="fp-btn fp-btn-ghost">Volver a modo Privado</button>
        </div>`;
    }
    if (state.tab === "resumen") mainHtml += renderResumen(rep, st, details);
    else if (state.tab === "hoy") mainHtml += renderMiJefaturaHoyTab(dash);
    else if (state.tab === "analisis") mainHtml += renderAnalisisTab(dash);
    else if (state.tab === "asistencia") mainHtml += renderAsistenciaTab(rep, details, dash);
    else if (state.tab === "estudiantes") mainHtml += renderEstudiantes(rep, details);
    else if (state.tab === "anotaciones") mainHtml += renderAnotaciones(details);
    else if (state.tab === "atrasos") mainHtml += renderAtrasosYRiesgo(details);
    else if (state.tab === "rankings") mainHtml += renderRankings(st);
    else if (state.tab === "historial") mainHtml += renderHistorialTab(dash);
    else if (state.tab === "nomina") mainHtml += renderNomina(rep);
    else mainHtml += renderSalidas(dash);
  }

  const annCount = details?.annotations_records?.length || 0;
  const riskCount = details?.risk_students?.length || 0;
  const snapCount = dash?.history_snapshots?.length || 0;
  const hoyCount =
    (dash?.active_jefatura?.overdue?.length || 0) +
    (dash?.active_jefatura?.alerts?.filter((a) => ["open", "reviewed"].includes(a.status)).length || 0);
  const allTabs: [TabKey, string][] = [
    ["resumen", "Resumen"],
    ["hoy", `Mi Jefatura Hoy${hoyCount ? ` (${hoyCount})` : ""}`],
    ["analisis", "Análisis"],
    ["asistencia", "Asistencia"],
    ["estudiantes", `Estudiantes (${st?.total_students ?? 0})`],
    ["anotaciones", `Anotaciones${annCount ? ` (${annCount})` : ""}`],
    ["atrasos", `Atrasos y Riesgo${riskCount ? ` (${riskCount})` : ""}`],
    ["rankings", "Rankings"],
    ["historial", `Historial${snapCount ? ` (${snapCount})` : ""}`],
    ["nomina", "Nómina (PPT)"],
    ["salidas", `Salidas (${fileCount})`],
  ];
  const visibleTabs = state.projectorMode ? allTabs.filter(([k]) => !projPrivateTabs.includes(k)) : allTabs;

  root.innerHTML = `
    <div class="fp-shell">
      <header class="fp-header">
        <div class="fp-brand">
          ${SHIELD_SVG}
          <div>
            <h1 class="fp-title">Centro Jefatura</h1>
            <div class="fp-sub">${esc(schoolTitle)} · ${esc(rep ? `${rep.course} · ${rep.period}` : state.syncCourse || "Sin curso seleccionado")}${dash?.updated_at && dash.has_data ? ` · ${esc(dash.source_label)}` : ""}</div>
          </div>
        </div>
        <div class="fp-controls">
          <button type="button" id="btnTopChrome" class="fp-btn" ${state.busy ? "disabled" : ""} title="Abrir Chrome dedicado en Lirmi">${ICONS.globe} Chrome Lirmi</button>
          <div class="fp-popover-anchor">
            <div class="fp-split-btn">
              <button type="button" id="btnSyncPrimary" class="fp-btn fp-btn-primary fp-split-main" ${state.busy ? "disabled" : ""}>${ICONS.refresh} Sincronizar rápido</button>
              <button type="button" id="btnSyncMenu" class="fp-btn fp-btn-primary fp-split-caret" aria-label="Opciones de sincronización Lirmi">${ICONS.chevron}</button>
            </div>
            ${syncPopover}
          </div>
          <div class="fp-popover-anchor">
            <button type="button" id="btnToggleLoad" class="fp-btn">${ICONS.upload} JSON / Demo</button>
            ${loadPopover}
          </div>
          <div class="fp-popover-anchor">
            <button type="button" id="btnToggleFiles" class="fp-btn">${ICONS.folder} Salidas (${fileCount})</button>
            ${filesPopover}
          </div>
          <button type="button" id="btnTopGenerate" class="fp-btn" ${!rep || state.busy ? "disabled" : ""}>${ICONS.ppt} PPTX</button>
          <button type="button" id="btnToggleProjector" class="fp-btn ${state.privacyMode === "reunion" ? "fp-btn-primary" : "fp-btn-ghost"}" title="Modo Reunión: oculta fichas e incidencias individuales">Proyector</button>
          <button type="button" id="btnToggleAnonymous" class="fp-btn ${state.privacyMode === "anonimo" ? "fp-btn-primary" : "fp-btn-ghost"}" title="Modo Anónimo: solo indicadores agregados, cero nombres">Anónimo</button>
          <button type="button" id="btnOpenConfigModal" class="fp-btn fp-btn-ghost" title="Configuración institucional y calendario escolar">Ajustes</button>
          <div class="fp-popover-anchor">
            <button type="button" id="btnToggleUpdate" class="fp-btn fp-btn-ghost" title="Buscar actualizaciones">v${esc(curVer)}${upd?.update_available ? " ●" : ""}</button>
            ${updatePopover}
          </div>
          <button type="button" id="btnThemeToggle" class="fp-btn fp-btn-ghost" title="Cambiar tema claro/oscuro">${ICONS.sun}</button>
        </div>
      </header>

      ${
        dash?.has_data
          ? `<nav class="fp-tabs" role="tablist" aria-label="Vistas de Centro Jefatura">
              ${visibleTabs
                .map(
                  ([key, label]) =>
                    `<button type="button" role="tab" aria-selected="${state.tab === key}" class="fp-tab ${state.tab === key ? "is-active" : ""}" data-tab="${key}">${label}</button>`
                )
                .join("")}
            </nav>`
          : ""
      }

      ${
        !state.projectorMode && snapCount > 0
          ? `<div class="fp-toolbar" style="gap:8px">
              <div class="fp-inline-form" style="flex:1;max-width:380px">
                <input id="inpGlobalStudentSearch" class="fp-input" value="${esc(state.globalSearch)}" placeholder="Búsqueda global de ficha en historial..." />
                <button type="button" id="btnGlobalSearchGo" class="fp-btn">Buscar ficha</button>
              </div>
              ${
                state.globalSearchHits.length
                  ? `<div class="fp-pill-row">${state.globalSearchHits
                      .slice(0, 5)
                      .map(
                        (h) =>
                          `<button type="button" class="fp-chart-link" data-open-dossier-key="${esc(h.student_key)}" data-open-dossier-name="${esc(h.name)}">${esc(h.name)} · ${esc(h.course)}</button>`
                      )
                      .join("")}</div>`
                  : ""
              }
            </div>`
          : ""
      }

      <div id="fpToast" role="status" aria-live="polite" class="fp-toast is-${state.toastTone} ${state.toast ? "is-visible" : ""}">${esc(state.toast)}</div>
      <main class="fp-stack">${mainHtml}</main>
      ${renderModals(dash, rep)}
    </div>
  `;

  bindEvents();
}

function bindFileInput(id: string): void {
  document.getElementById(id)?.addEventListener("change", (ev) => {
    const file = (ev.target as HTMLInputElement).files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        void handleParseJsonText(reader.result);
      }
    };
    reader.readAsText(file, "utf-8");
  });
}

function keepFocusInput(id: string, onUpdate: (val: string) => void): void {
  document.getElementById(id)?.addEventListener("input", (e) => {
    onUpdate((e.target as HTMLInputElement).value);
    render();
    const inp = document.getElementById(id) as HTMLInputElement | null;
    if (inp) {
      inp.focus();
      inp.setSelectionRange(inp.value.length, inp.value.length);
    }
  });
}

function bindEvents(): void {
  document.getElementById("btnTopChrome")?.addEventListener("click", () => void handleLaunchChromeLirmi());
  document.getElementById("btnSyncPrimary")?.addEventListener("click", () => void handleFastSyncCdp());
  document.getElementById("btnSyncMenu")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "sync" ? null : "sync";
    render();
  });
  document.getElementById("btnToggleLoad")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "load" ? null : "load";
    render();
  });
  document.getElementById("btnToggleFiles")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "files" ? null : "files";
    render();
  });
  document.getElementById("btnToggleUpdate")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = state.openPopover === "update" ? null : "update";
    render();
  });
  document.getElementById("btnCheckUpdates")?.addEventListener("click", () => void handleCheckUpdates());
  document.getElementById("btnApplyUpdate")?.addEventListener("click", () => void handleApplyUpdate());
  document.getElementById("btnRollbackUpdate")?.addEventListener("click", () => void handleRollbackUpdate());
  document.getElementById("btnOpenReleaseUrl")?.addEventListener("click", async (e) => {
    const url = (e.currentTarget as HTMLElement).dataset.releaseUrl || "";
    if (!url) return;
    try {
      await app.openLink({ url });
    } catch {
      window.open(url, "_blank", "noopener,noreferrer");
    }
  });
  document.getElementById("btnThemeToggle")?.addEventListener("click", () => {
    applyTheme(state.darkMode ? "light" : "dark");
  });
  document.getElementById("btnToggleProjector")?.addEventListener("click", () => {
    setPrivacyMode(state.privacyMode === "reunion" ? "privado" : "reunion");
    render();
  });
  document.getElementById("btnToggleAnonymous")?.addEventListener("click", () => {
    setPrivacyMode(state.privacyMode === "anonimo" ? "privado" : "anonimo");
    render();
  });
  document.getElementById("btnExitProjector")?.addEventListener("click", () => {
    setPrivacyMode("privado");
    render();
  });
  document.getElementById("btnOpenConfigModal")?.addEventListener("click", () => {
    state.openPopover = null;
    state.activeModal = "config";
    render();
  });
  document.getElementById("btnTopGenerate")?.addEventListener("click", () => void openPreExportReview());
  document.getElementById("btnPopoverGenerate")?.addEventListener("click", () => void openPreExportReview());
  document.getElementById("btnGenSalidas")?.addEventListener("click", () => void openPreExportReview());
  document.getElementById("inpTraspasoTemplate")?.addEventListener("input", (e) => {
    state.traspasoTemplateDraft = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnGenTraspasoDocx")?.addEventListener("click", () => void handleGenerateTraspasoDocx());
  document.getElementById("btnOnboardDemo")?.addEventListener("click", () => void handleLoadDemo());
  document.getElementById("btnPopoverDemo")?.addEventListener("click", () => void handleLoadDemo());
  document.getElementById("btnOpenClearModal")?.addEventListener("click", () => {
    state.openPopover = null;
    state.activeModal = "clear";
    render();
  });
  document.getElementById("btnRefreshFiles")?.addEventListener("click", () => void refreshDashboard());
  document.getElementById("btnAttachSalidas")?.addEventListener("click", () => void attachOutputContext());
  document.getElementById("btnRestoreOfficial")?.addEventListener("click", () => void handleRestoreOfficial());
  document.getElementById("btnNominaRestore")?.addEventListener("click", () => void handleRestoreOfficial());
  document.getElementById("btnRestoreBackup")?.addEventListener("click", () => void handleRestoreBackup());
  document.getElementById("btnToggleReconcil")?.addEventListener("click", () => {
    state.showReconcil = !state.showReconcil;
    render();
  });
  document.getElementById("btnRetryFailedSources")?.addEventListener("click", () => {
    const failed = state.dash?.sync_meta?.failed_sources || [];
    if (failed.length) void handleFastSyncCdp(failed);
  });

  // Modals (pre-export, config, selective clear)
  document.getElementById("btnCloseModal")?.addEventListener("click", () => {
    state.activeModal = null;
    render();
  });
  document.getElementById("btnCancelModal")?.addEventListener("click", () => {
    state.activeModal = null;
    render();
  });
  document.getElementById("fpModalBackdrop")?.addEventListener("click", (e) => {
    if (e.target === e.currentTarget) {
      state.activeModal = null;
      render();
    }
  });
  document.getElementById("chkAllowCriticalExport")?.addEventListener("change", (e) => {
    state.allowCriticalExport = (e.target as HTMLInputElement).checked;
    render();
  });
  document.getElementById("chkAnonymousExport")?.addEventListener("change", (e) => {
    state.anonymousExport = (e.target as HTMLInputElement).checked;
    render();
  });
  document.getElementById("btnConfirmGeneratePpts")?.addEventListener("click", () => {
    void handleGeneratePpts(state.allowCriticalExport, state.anonymousExport);
  });
  document.getElementById("inpCfgSchoolName")?.addEventListener("input", (e) => {
    state.cfgSchoolName = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCfgYear")?.addEventListener("input", (e) => {
    state.cfgYear = (e.target as HTMLInputElement).value;
  });
  document.getElementById("selCfgDefaultCourse")?.addEventListener("change", (e) => {
    state.cfgDefaultCourse = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("inpCfgS1Start")?.addEventListener("input", (e) => {
    state.cfgS1Start = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCfgS1End")?.addEventListener("input", (e) => {
    state.cfgS1End = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCfgS2Start")?.addEventListener("input", (e) => {
    state.cfgS2Start = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCfgS2End")?.addEventListener("input", (e) => {
    state.cfgS2End = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCfgInactivity")?.addEventListener("input", (e) => {
    state.cfgInactivityMin = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnSaveSchoolConfig")?.addEventListener("click", () => void handleSaveSchoolConfig());
  document.querySelectorAll<HTMLElement>("[data-clear-scope]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sc = btn.dataset.clearScope || "session";
      void handleClearData(sc);
    });
  });

  // Sync popover controls
  document.getElementById("selSyncCourse")?.addEventListener("change", (e) => {
    state.syncCourse = (e.target as HTMLSelectElement).value;
    resetCourseViewState();
  });
  document.getElementById("selSyncPeriod")?.addEventListener("change", (e) => {
    state.syncPeriod = (e.target as HTMLSelectElement).value;
    const d = defaultDatesForPeriod(state.syncPeriod, state.syncCutoff);
    state.syncStartDate = d.start;
    state.syncCutoff = d.cutoff;
    const inpStart = document.getElementById("inpSyncStart") as HTMLInputElement | null;
    const inpCut = document.getElementById("inpSyncCutoff") as HTMLInputElement | null;
    if (inpStart) inpStart.value = d.start;
    if (inpCut) inpCut.value = d.cutoff;
  });
  document.getElementById("inpSyncStart")?.addEventListener("input", (e) => {
    state.syncStartDate = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpSyncCutoff")?.addEventListener("input", (e) => {
    state.syncCutoff = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpSyncFolder")?.addEventListener("input", (e) => {
    state.syncFolderDraft = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnFastSyncCdp")?.addEventListener("click", () => void handleFastSyncCdp());
  document.getElementById("btnLaunchChrome")?.addEventListener("click", () => void handleLaunchChromeLirmi());
  document.getElementById("btnSyncFolder")?.addEventListener("click", () => void handleSyncExportsFolder());
  document.getElementById("btnSyncBrowser")?.addEventListener("click", () => void handleSyncViaBrowser());

  // Onboarding controls
  document.getElementById("selOnboardCourse")?.addEventListener("change", (e) => {
    state.syncCourse = (e.target as HTMLSelectElement).value;
    resetCourseViewState();
  });
  document.getElementById("selOnboardPeriod")?.addEventListener("change", (e) => {
    state.syncPeriod = (e.target as HTMLSelectElement).value;
    const d = defaultDatesForPeriod(state.syncPeriod, state.syncCutoff);
    state.syncStartDate = d.start;
    state.syncCutoff = d.cutoff;
    const inpStart = document.getElementById("inpOnboardStart") as HTMLInputElement | null;
    const inpCut = document.getElementById("inpOnboardCutoff") as HTMLInputElement | null;
    if (inpStart) inpStart.value = d.start;
    if (inpCut) inpCut.value = d.cutoff;
  });
  document.getElementById("inpOnboardStart")?.addEventListener("input", (e) => {
    state.syncStartDate = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpOnboardCutoff")?.addEventListener("input", (e) => {
    state.syncCutoff = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnOnboardChrome")?.addEventListener("click", () => void handleLaunchChromeLirmi());
  document.getElementById("btnOnboardFastSync")?.addEventListener("click", () => void handleFastSyncCdp());
  document.getElementById("btnOnboardLirmi")?.addEventListener("click", () => void handleSyncViaBrowser());
  document.getElementById("btnOnboardFolder")?.addEventListener("click", (e) => {
    e.stopPropagation();
    state.openPopover = "sync";
    render();
  });

  bindFileInput("inpOnboardFile");
  bindFileInput("inpPopoverFile");

  document.getElementById("txtJsonPaste")?.addEventListener("input", (e) => {
    state.jsonPasteDraft = (e.target as HTMLTextAreaElement).value;
  });
  document.getElementById("btnApplyJsonPaste")?.addEventListener("click", () => {
    if (state.jsonPasteDraft.trim()) void handleParseJsonText(state.jsonPasteDraft);
  });

  document.getElementById("inpPopoverOutDir")?.addEventListener("input", (e) => {
    state.outDirDraft = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpOutDirSalidas")?.addEventListener("input", (e) => {
    state.outDirDraft = (e.target as HTMLInputElement).value;
  });

  document.querySelectorAll<HTMLElement>("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = (btn.dataset.tab as TabKey) || "resumen";
      state.openPopover = null;
      render();
    });
  });
  document.querySelectorAll<HTMLElement>("[data-go-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.tab = (btn.dataset.goTab as TabKey) || "resumen";
      state.openPopover = null;
      render();
    });
  });

  // Asistencia tab controls
  keepFocusInput("inpSearchAtt", (val) => {
    state.attSearch = val;
  });
  document.querySelectorAll<HTMLElement>("[data-att-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.attFilter = (btn.dataset.attFilter as typeof state.attFilter) || "all";
      render();
    });
  });

  // Simulador de proyección de asistencia (Fase 4)
  document.getElementById("inpSimTargetPct")?.addEventListener("input", (e) => {
    state.simTargetPct = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpSimRemainingDays")?.addEventListener("input", (e) => {
    state.simRemainingDays = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnRunAttSim")?.addEventListener("click", () => void handleRunAttSim());

  // Análisis pedagógico y reconocimiento (Fase 4)
  document.querySelectorAll<HTMLElement>("[data-analisis-sub]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.analisisSubTab = (btn.dataset.analisisSub as typeof state.analisisSubTab) || "radar";
      render();
    });
  });
  keepFocusInput("inpHeatSearch", (val) => {
    state.heatSearch = val;
  });
  document.getElementById("selHeatSubj")?.addEventListener("change", (e) => {
    state.heatSubjFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.getElementById("selHeatBand")?.addEventListener("change", (e) => {
    state.heatBandFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  keepFocusInput("inpMatrixSearch", (val) => {
    state.matrixSearch = val;
  });
  document.getElementById("selMatrixFilter")?.addEventListener("change", (e) => {
    state.matrixFilter = (e.target as HTMLSelectElement).value as typeof state.matrixFilter;
    render();
  });
  document.getElementById("selRecogBaseline")?.addEventListener("change", (e) => {
    state.recogBaselineId = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("btnSuggestRecognitions")?.addEventListener("click", () => void handleSuggestRecognitions());
  document.getElementById("selRecogStudent")?.addEventListener("change", (e) => {
    state.recogStudentKey = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("selRecogCat")?.addEventListener("change", (e) => {
    state.recogCat = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("inpRecogBasis")?.addEventListener("input", (e) => {
    state.recogBasis = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpRecogNote")?.addEventListener("input", (e) => {
    state.recogNote = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnSaveRecognition")?.addEventListener("click", () => void handleSaveRecognition());
  document.querySelectorAll<HTMLElement>("[data-recog-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rid = Number(btn.dataset.recogId);
      const st = (btn.dataset.recogStatus || "confirmed") as "confirmed" | "dismissed" | "suggested";
      if (rid) void handleUpdateRecognitionStatus(rid, st);
    });
  });
  document.getElementById("inpGoalTitle")?.addEventListener("input", (e) => {
    state.goalTitle = (e.target as HTMLInputElement).value;
  });
  document.getElementById("selGoalCat")?.addEventListener("change", (e) => {
    state.goalCat = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("inpGoalTarget")?.addEventListener("input", (e) => {
    state.goalTarget = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpGoalDue")?.addEventListener("input", (e) => {
    state.goalDue = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpGoalPlan")?.addEventListener("input", (e) => {
    state.goalPlan = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnSaveCourseGoal")?.addEventListener("click", () => void handleSaveCourseGoal());
  document.querySelectorAll<HTMLElement>("[data-goal-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const gid = Number(btn.dataset.goalId);
      const st = btn.dataset.goalStatus || "achieved";
      if (gid) void handleUpdateCourseGoal(gid, st);
    });
  });

  // Estudiantes detail view
  keepFocusInput("inpSearchDetail", (val) => {
    state.detailSearch = val;
  });
  document.querySelectorAll<HTMLElement>("[data-detail-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.detailFilter = (btn.dataset.detailFilter as typeof state.detailFilter) || "all";
      render();
    });
  });
  document.querySelectorAll<HTMLElement>("[data-select-student]").forEach((tr) => {
    tr.addEventListener("click", () => {
      const name = tr.dataset.selectStudent || "";
      state.selectedStudentName = state.selectedStudentName === name ? "" : name;
      render();
    });
  });
  document.getElementById("btnCloseStudentDetail")?.addEventListener("click", () => {
    state.selectedStudentName = "";
    render();
  });
  document.getElementById("btnGoStudentAnn")?.addEventListener("click", (e) => {
    const sName = (e.currentTarget as HTMLElement).dataset.annStudent || "";
    state.annStudentFilter = sName;
    state.annKindFilter = "all";
    state.tab = "anotaciones";
    render();
  });

  // Anotaciones view
  keepFocusInput("inpSearchAnn", (val) => {
    state.annSearch = val;
  });
  document.getElementById("selAnnStudent")?.addEventListener("change", (e) => {
    state.annStudentFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.querySelectorAll<HTMLElement>("[data-ann-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.annKindFilter = (btn.dataset.annFilter as typeof state.annKindFilter) || "all";
      render();
    });
  });

  // Historial SQLite & Ficha Integral handlers
  document.getElementById("btnGlobalSearchGo")?.addEventListener("click", () => {
    const inp = document.getElementById("inpGlobalStudentSearch") as HTMLInputElement | null;
    void handleGlobalStudentSearch(inp?.value || state.globalSearch);
  });
  document.getElementById("inpGlobalStudentSearch")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      void handleGlobalStudentSearch((e.target as HTMLInputElement).value);
    }
  });
  document.querySelectorAll<HTMLElement>("[data-open-dossier-key]").forEach((el) => {
    el.addEventListener("click", (e) => {
      e.stopPropagation();
      const sk = el.dataset.openDossierKey || "";
      const sn = el.dataset.openDossierName || "";
      void handleOpenDossier(sk, sn);
    });
  });
  document.getElementById("btnBackupHistoryDb")?.addEventListener("click", () => void handleBackupHistoryDb());
  document.querySelectorAll<HTMLElement>("[data-restore-db]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const bp = btn.dataset.restoreDb || "";
      if (bp) void handleRestoreHistoryDb(bp);
    });
  });
  document.querySelectorAll<HTMLElement>("[data-load-snapshot]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.loadSnapshot);
      if (id) void handleLoadHistorySnapshot(id);
    });
  });
  document.querySelectorAll<HTMLElement>("[data-toggle-meeting]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = Number(btn.dataset.toggleMeeting);
      const isCur = btn.dataset.meetingCur === "1";
      if (id) void handleToggleMeetingRef(id, isCur);
    });
  });
  document.getElementById("selCompareA")?.addEventListener("change", (e) => {
    state.compareAId = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("selCompareB")?.addEventListener("change", (e) => {
    state.compareBId = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("btnCompareSnapshots")?.addEventListener("click", () => void handleCompareSnapshots());

  // Phase 3: Mi Jefatura Hoy & Dossier follow-up handlers
  document.querySelectorAll<HTMLElement>("[data-hoy-sub]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.hoySubTab = (btn.dataset.hoySub as typeof state.hoySubTab) || "agenda";
      render();
    });
  });
  document.getElementById("selAlertDimFilter")?.addEventListener("change", (e) => {
    state.alertDimFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.getElementById("selAlertStatusFilter")?.addEventListener("change", (e) => {
    state.alertStatusFilter = (e.target as HTMLSelectElement).value;
    render();
  });
  document.querySelectorAll<HTMLElement>("[data-alert-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const aid = Number(btn.dataset.alertId);
      const act = btn.dataset.alertAction as "review" | "snooze" | "dismiss" | "close" | "reopen";
      if (aid && act) void handleUpdateAlertStatus(aid, act);
    });
  });
  document.querySelectorAll<HTMLElement>("[data-alert-dismiss-open]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.alertDismissId = Number(btn.dataset.alertDismissOpen) || null;
      state.alertDismissReason = "";
      render();
    });
  });
  document.getElementById("inpAlertDismissReason")?.addEventListener("input", (e) => {
    state.alertDismissReason = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnConfirmAlertDismiss")?.addEventListener("click", (e) => {
    const aid = Number((e.currentTarget as HTMLElement).dataset.alertId);
    if (aid) void handleUpdateAlertStatus(aid, "dismiss", state.alertDismissReason.trim());
  });
  document.getElementById("btnCancelAlertDismiss")?.addEventListener("click", () => {
    state.alertDismissId = null;
    state.alertDismissReason = "";
    render();
  });

  document.querySelectorAll<HTMLElement>("[data-open-outcome]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const cid = Number(btn.dataset.openOutcome) || null;
      state.outcomeCommitId = state.outcomeCommitId === cid ? null : cid;
      state.outcomeStatus = "fulfilled";
      state.outcomeNote = "";
      render();
    });
  });
  document.getElementById("selOutcomeStatus")?.addEventListener("change", (e) => {
    state.outcomeStatus = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("inpOutcomeNote")?.addEventListener("input", (e) => {
    state.outcomeNote = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnSaveOutcome")?.addEventListener("click", (e) => {
    const cid = Number((e.currentTarget as HTMLElement).dataset.commitId);
    if (cid) void handleUpdateCommitmentOutcome(cid);
  });
  document.getElementById("btnCancelOutcome")?.addEventListener("click", () => {
    state.outcomeCommitId = null;
    state.outcomeNote = "";
    render();
  });

  document.querySelectorAll<HTMLElement>("[data-ref-status]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rid = Number(btn.dataset.refId);
      const st = btn.dataset.refStatus || "";
      if (rid && st) void handleUpdateReferralStatus(rid, st);
    });
  });

  document.querySelectorAll<HTMLInputElement>("[data-rule-enabled]").forEach((chk) => {
    chk.addEventListener("change", () => {
      const idx = Number(chk.dataset.ruleEnabled);
      if (state.rulesDraft[idx]) state.rulesDraft[idx].enabled = chk.checked;
    });
  });
  document.querySelectorAll<HTMLInputElement>("[data-rule-thresh]").forEach((inp) => {
    inp.addEventListener("input", () => {
      const idx = Number(inp.dataset.ruleThresh);
      if (state.rulesDraft[idx]) state.rulesDraft[idx].threshold = Number(inp.value);
    });
  });
  document.querySelectorAll<HTMLInputElement>("[data-rule-sec]").forEach((inp) => {
    inp.addEventListener("input", () => {
      const idx = Number(inp.dataset.ruleSec);
      if (state.rulesDraft[idx]) state.rulesDraft[idx].secondary_threshold = Number(inp.value);
    });
  });
  document.getElementById("btnSaveAlertRules")?.addEventListener("click", () => void handleSaveAlertRules());

  // Dossier local form controls
  document.getElementById("btnDossierNewInterview")?.addEventListener("click", () => {
    state.dossierForm = state.dossierForm === "interview" ? "none" : "interview";
    render();
  });
  document.getElementById("btnDossierNewCommitment")?.addEventListener("click", () => {
    state.dossierForm = state.dossierForm === "commitment" ? "none" : "commitment";
    render();
  });
  document.getElementById("btnDossierNewReferral")?.addEventListener("click", () => {
    state.dossierForm = state.dossierForm === "referral" ? "none" : "referral";
    render();
  });
  document.getElementById("btnDossierCancelForm")?.addEventListener("click", () => {
    state.dossierForm = "none";
    render();
  });
  document.getElementById("inpIvDate")?.addEventListener("input", (e) => {
    state.ivDate = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpIvResp")?.addEventListener("input", (e) => {
    state.ivResp = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpIvPart")?.addEventListener("input", (e) => {
    state.ivPart = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpIvNextRev")?.addEventListener("input", (e) => {
    state.ivNextRev = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpIvTopic")?.addEventListener("input", (e) => {
    state.ivTopic = (e.target as HTMLInputElement).value;
  });
  document.getElementById("selIvRef")?.addEventListener("change", (e) => {
    state.ivRef = (e.target as HTMLSelectElement).value;
  });
  document.getElementById("inpIvNotes")?.addEventListener("input", (e) => {
    state.ivNotes = (e.target as HTMLTextAreaElement).value;
  });
  document.getElementById("btnHoySaveInterview")?.addEventListener("click", () => void handleSaveStudentInterview());

  document.getElementById("inpCmResp")?.addEventListener("input", (e) => {
    state.cmResp = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCmDue")?.addEventListener("input", (e) => {
    state.cmDue = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpCmNextRev")?.addEventListener("input", (e) => {
    state.cmNextRev = (e.target as HTMLInputElement).value;
  });
  document.getElementById("selCmAlert")?.addEventListener("change", (e) => {
    const val = (e.target as HTMLSelectElement).value;
    state.cmAlertId = val ? Number(val) : null;
  });
  document.getElementById("inpCmAction")?.addEventListener("input", (e) => {
    state.cmAction = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnHoySaveCommitment")?.addEventListener("click", () => void handleSaveStudentCommitment());

  document.getElementById("inpRfArea")?.addEventListener("input", (e) => {
    state.rfArea = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpRfNextRev")?.addEventListener("input", (e) => {
    state.rfNextRev = (e.target as HTMLInputElement).value;
  });
  document.getElementById("inpRfReason")?.addEventListener("input", (e) => {
    state.rfReason = (e.target as HTMLInputElement).value;
  });
  document.getElementById("btnHoySaveReferral")?.addEventListener("click", () => void handleSaveStudentReferral());

  // Phase 3.1: Rectify ambiguous links & Storage Admin handlers
  document.querySelectorAll<HTMLSelectElement>("[data-rectify-sel]").forEach((sel) => {
    sel.addEventListener("change", () => {
      const eid = Number(sel.dataset.rectifySel);
      if (eid) state.rectifyTargets[eid] = sel.value;
    });
  });
  document.querySelectorAll<HTMLInputElement>("[data-rectify-reason]").forEach((inp) => {
    inp.addEventListener("input", () => {
      const eid = Number(inp.dataset.rectifyReason);
      if (eid) state.rectifyReasons[eid] = inp.value;
    });
  });
  document.querySelectorAll<HTMLElement>("[data-rectify-go]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const eid = Number(btn.dataset.rectifyGo);
      if (eid) void handleRectifyEventLink(eid);
    });
  });
  document.querySelectorAll<HTMLElement>("[data-admin-action]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const act = btn.dataset.adminAction || "";
      const id = btn.dataset.adminId || "";
      const yr = btn.dataset.adminYear ? Number(btn.dataset.adminYear) : undefined;
      if (act && id) void handleAdminPreview(act, id, yr);
    });
  });
  document.getElementById("btnConfirmAdminAction")?.addEventListener("click", () => void handleAdminConfirm());
  document.getElementById("btnCancelAdminAction")?.addEventListener("click", () => {
    state.adminPending = null;
    render();
  });

  // Salidas links
  document.querySelectorAll<HTMLElement>("[data-open-uri]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const uri = btn.dataset.openUri || "";
      if (!uri) return;
      try {
        await app.openLink({ url: uri });
      } catch (err) {
        setToast(err instanceof Error ? err.message : String(err), "error");
        render();
      }
    });
  });
  document.querySelectorAll<HTMLElement>("[data-copy-path]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pathStr = btn.dataset.copyPath || "";
      try {
        await navigator.clipboard.writeText(pathStr);
        setToast("Ruta copiada al portapapeles.", "ok");
      } catch {
        setToast(pathStr, "info");
      }
      render();
    });
  });

  // Nomina (PPT) controls
  const d = state.draft;
  if (d) {
    const bindText = (id: string, key: "course" | "period" | "cutoff") => {
      document.getElementById(id)?.addEventListener("input", (e) => {
        d[key] = (e.target as HTMLInputElement).value;
        state.dirty = true;
      });
    };
    const bindNullableNum = (id: string, key: "classGrade" | "classAttendance" | "positive" | "negative", isInt = false) => {
      document.getElementById(id)?.addEventListener("input", (e) => {
        const raw = (e.target as HTMLInputElement).value.trim();
        if (raw === "") d[key] = null;
        else {
          const parsed = isInt ? parseInt(raw, 10) : parseFloat(raw);
          if (!Number.isNaN(parsed)) d[key] = parsed;
        }
        state.dirty = true;
      });
    };
    bindText("inpCourse", "course");
    bindText("inpPeriod", "period");
    bindText("inpCutoff", "cutoff");
    bindNullableNum("inpClassGrade", "classGrade");
    bindNullableNum("inpClassAtt", "classAttendance");
    bindNullableNum("inpPos", "positive", true);
    bindNullableNum("inpNeg", "negative", true);

    keepFocusInput("inpSearchStudent", (val) => {
      state.search = val;
    });
    document.getElementById("btnAddStudent")?.addEventListener("click", () => {
      d.students.push({ name: "Nuevo estudiante", grade: null, attendance: null });
      state.dirty = true;
      render();
    });
    document.getElementById("btnSaveDraft")?.addEventListener("click", () => void handleSaveDraft());

    document.querySelectorAll<HTMLElement>("[data-student-row]").forEach((tr) => {
      const idx = Number(tr.dataset.studentRow);
      tr.querySelectorAll<HTMLInputElement>("[data-st-field]").forEach((inp) => {
        inp.addEventListener("input", () => {
          const field = inp.dataset.stField as "name" | "grade" | "attendance";
          if (field === "name") {
            d.students[idx].name = inp.value;
          } else {
            const val = inp.value.trim();
            d.students[idx][field] = val === "" ? null : Number(val);
          }
          state.dirty = true;
        });
      });
    });
    document.querySelectorAll<HTMLElement>("[data-del-student]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.delStudent);
        d.students.splice(idx, 1);
        state.dirty = true;
        render();
      });
    });
  }
}

document.addEventListener("pointerdown", resetInactivityTimer, { passive: true });
document.addEventListener("keydown", resetInactivityTimer, { passive: true });

document.addEventListener("click", (e) => {
  if (!state.openPopover) return;
  const target = e.target as Node;
  const map = {
    sync: ["syncPopover", "btnSyncPrimary", "btnSyncMenu"],
    load: ["loadPopover", "btnToggleLoad"],
    files: ["filesPopover", "btnToggleFiles"],
    update: ["updatePopover", "btnToggleUpdate"],
  };
  const ids = map[state.openPopover];
  const pop = document.getElementById(ids[0]);
  const hitTrigger = ids.slice(1).some((id) => document.getElementById(id)?.contains(target));
  if (pop && !pop.contains(target) && !hitTrigger) {
    state.openPopover = null;
    render();
  }
});

app.ontoolinput = () => {
  render();
};
app.ontoolresult = () => {
  void refreshDashboard();
};
app.ontoolcancelled = () => {
  state.busy = false;
  setToast("Operación cancelada.", "info");
  render();
};
app.onhostcontextchanged = (ctx) => {
  applyTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function init(): Promise<void> {
  render();
  await app.connect();
  state.caps = (app.getHostCapabilities() as Record<string, unknown>) || {};
  const ctx = app.getHostContext();
  applyTheme(ctx?.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  await refreshDashboard();
}

init().catch((err) => {
  const root = document.getElementById("app");
  if (root) {
    root.innerHTML = `<div class="fp-shell"><div class="fp-panel">Error iniciando Centro Jefatura: ${esc(err)}</div></div>`;
  }
});
