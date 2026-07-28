export interface Paginated<T> {
  data: T[];
  total: number;
  page: number;
  limit: number;
}

export interface Office {
  id: number;
  name: string;
  city: string;
  country: string;
  address?: string;
  timezone: string;
  is_active: boolean;
  headcount?: number;
}

export interface Department {
  id: number;
  name: string;
  code: string;
  description?: string;
  head_id?: number;
  is_active: boolean;
  headcount?: number;
  head?: { id: number; emp_code: string; first_name: string; last_name: string };
}

export interface Designation {
  id: number;
  title: string;
  level_band: string;
  department_id?: number;
  is_active: boolean;
}

export interface DeptMinimal { id: number; name: string; code: string }
export interface DesigMinimal { id: number; title: string; level_band: string }
export interface OfficeMinimal { id: number; name: string; city: string; country: string }
export interface ManagerMinimal { id: number; emp_code: string; first_name: string; last_name: string }

export interface Employee {
  id: number;
  emp_code: string;
  first_name: string;
  last_name: string;
  middle_name?: string;
  gender: string;
  date_of_birth: string;
  personal_email?: string;
  office_email: string;
  phone_personal?: string;
  phone_office?: string;
  emergency_contact_name?: string;
  emergency_contact_phone?: string;
  emergency_contact_rel?: string;
  present_address?: string;
  city?: string;
  state?: string;
  pincode?: string;
  nationality: string;
  blood_group?: string;
  marital_status?: string;
  department_id: number;
  designation_id: number;
  office_id: number;
  manager_id?: number;
  employment_status: string;
  employment_type: string;
  date_joined: string;
  probation_end_date?: string;
  confirmation_date?: string;
  exit_date?: string;
  exit_reason?: string;
  created_at: string;
  updated_at: string;
  department?: DeptMinimal;
  designation?: DesigMinimal;
  office?: OfficeMinimal;
  manager?: ManagerMinimal;
}

export interface Team {
  id: number;
  name: string;
  code: string;
  description?: string;
  department_id: number;
  product_type: string;
  team_lead_id?: number;
  is_active: boolean;
  member_count?: number;
  department?: DeptMinimal;
  team_lead?: { id: number; emp_code: string; first_name: string; last_name: string };
  members?: TeamMember[];
}

export interface TeamMember {
  id: number;
  team_id: number;
  employee_id: number;
  role: string;
  joined_date: string;
  left_date?: string;
  employee?: { id: number; emp_code: string; first_name: string; last_name: string; office_email: string };
}

export interface SalaryStructure {
  id: number;
  employee_id: number;
  effective_from: string;
  ctc_annual: number;
  basic_monthly: number;
  hra_monthly: number;
  special_allowance: number;
  travel_allowance: number;
  medical_allowance: number;
  gross_monthly: number;
  net_monthly: number;
  pf_employee: number;
  tds_monthly: number;
  professional_tax: number;
}

export interface PayrollRecord {
  id: number;
  employee_id: number;
  payroll_month: number;
  payroll_year: number;
  days_worked: number;
  days_absent: number;
  gross_earnings: number;
  total_deductions: number;
  net_pay: number;
  payment_status: string;
  payment_date?: string;
}

export interface AttendanceRecord {
  id: number;
  employee_id: number;
  attendance_date: string;
  status: string;
  check_in?: string;
  check_out?: string;
  hours_worked?: number;
}

export interface LeaveType {
  id: number;
  code: string;
  name: string;
  days_per_year: number;
  is_paid: boolean;
  requires_approval: boolean;
  carry_forward: boolean;
  max_carry_forward: number;
  is_active: boolean;
  counts_calendar_days: boolean;
  half_day_allowed: boolean;
}

export interface LeaveBalance {
  id: number;
  employee_id: number;
  leave_type_id: number;
  year: number;
  allocated: number;
  used: number;
  pending: number;
  balance: number;
  leave_type?: LeaveType;
}

export interface LeavePreview {
  num_days: number;
  working_days: number;
  holidays: string[];
  weekend_days_excluded: number;
  balance_available: number | null;
  balance_after: number | null;
  is_paid: boolean;
  sufficient: boolean;
  message: string | null;
}

export interface Holiday {
  id: number;
  holiday_date: string;
  name: string;
  office_id: number | null;
  office_name: string | null;
  is_optional: boolean;
}

export interface LeaveApplication {
  id: number;
  employee_id: number;
  leave_type_id: number;
  start_date: string;
  end_date: string;
  num_days: number;
  reason?: string;
  status: "Pending" | "Approved" | "Rejected" | "Cancelled";
  is_half_day: boolean;
  approved_by_id?: number | null;
  approved_at?: string | null;
  rejection_reason?: string | null;
  cancelled_at?: string | null;
  cancellation_reason?: string | null;
  created_at: string;
  leave_type?: LeaveType;
  emp_code?: string | null;
  employee_name?: string | null;
}

export interface DashboardStats {
  total_employees: number;
  active_employees: number;
  total_departments: number;
  total_teams: number;
  total_offices: number;
  new_joiners_this_month: number;
}

export interface HeadcountItem { name: string; count: number }
export interface GenderRatioItem { gender: string; count: number }

export interface NewJoiner {
  id: number;
  emp_code: string;
  first_name: string;
  last_name: string;
  date_joined: string;
  department_name: string;
  designation_title: string;
}

export interface BirthdayItem {
  id: number;
  emp_code: string;
  first_name: string;
  last_name: string;
  date_of_birth: string;
  department_name: string;
}

export interface AttendanceTodayItem { status: string; count: number }

export interface ChatThreadSummary {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
}

export interface ChatMessage {
  id?: number;
  role: "user" | "assistant";
  content: string;
  tools_used?: string | null;
  created_at?: string;
}

export interface ChatThreadDetail {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

// ── Phase 1: document vault + onboarding + audit ─────────────────────────────

export interface EmployeeDocument {
  id: number;
  employee_id: number;
  doc_type: string;
  original_filename: string | null;
  mime_type: string | null;
  size_bytes: number | null;
  status: "Pending" | "Verified" | "Rejected";
  expiry_date: string | null;
  uploaded_at: string;
  verified_at: string | null;
  rejection_reason: string | null;
  has_file: boolean;
  emp_code?: string;
  employee_name?: string;
}

export interface OnboardingTemplateItem {
  id: number;
  title: string;
  description: string | null;
  required_doc_type: string | null;
  assignee_role: "employee" | "hr";
  due_days: number;
  sort_order: number;
}

export interface OnboardingTemplate {
  id: number;
  name: string;
  description: string | null;
  is_default: boolean;
  is_active: boolean;
  items: OnboardingTemplateItem[];
}

export interface OnboardingTask {
  id: number;
  title: string;
  description: string | null;
  required_doc_type: string | null;
  assignee_role: "employee" | "hr";
  due_date: string | null;
  status: "Pending" | "Done" | "Skipped";
  completed_at: string | null;
  sort_order: number;
}

export interface OnboardingChecklist {
  id: number;
  employee_id: number;
  template_id: number;
  created_at: string;
  completed_at: string | null;
  tasks: OnboardingTask[];
}

export interface ChecklistSummary {
  checklist_id: number;
  employee_id: number;
  emp_code: string;
  employee_name: string;
  created_at: string;
  total_tasks: number;
  done_tasks: number;
  overdue_tasks: number;
}

export interface AuditLogEntry {
  id: number;
  actor_email: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  before: Record<string, unknown> | null;
  after: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface StatutoryProfile {
  employee_id: number;
  aadhaar_last4: string | null;
  pan_last4: string | null;
  bank_account_last4: string | null;
  bank_ifsc: string | null;
  name_as_per_bank: string | null;
  has_uan: boolean;
  has_pf: boolean;
  has_esi: boolean;
  aadhaar_number?: string | null;
  pan_number?: string | null;
  uan_number?: string | null;
  pf_number?: string | null;
  esi_number?: string | null;
  bank_account_number?: string | null;
}

// ── Payroll workspace ────────────────────────────────────────────────────────
export interface PayrollRun {
  id: number;
  payroll_month: number;
  payroll_year: number;
  status: "Draft" | "Review" | "Finalized" | "Paid";
  employee_count: number;
  total_gross: number;
  total_deductions: number;
  total_net: number;
  finalized_at: string | null;
  paid_at: string | null;
  created_at: string;
}
export interface PayrollRunRow {
  employee_id: number;
  emp_code: string;
  employee_name: string;
  days_worked: number;
  days_absent: number;
  gross_earnings: number;
  total_deductions: number;
  net_pay: number;
  payment_status: string;
}
export interface PayrollRunDetail extends PayrollRun { rows: PayrollRunRow[] }
export interface SalaryRow {
  employee_id: number; emp_code: string; employee_name: string;
  department: string | null; ctc_annual: number; gross_monthly: number;
  net_monthly: number; effective_from: string;
}
export interface StatutoryRow {
  employee_id: number; emp_code: string; employee_name: string;
  pan_last4: string | null; aadhaar_last4: string | null;
  bank_account_last4: string | null; bank_ifsc: string | null; has_uan: boolean;
}

// ── Facilities workspace ─────────────────────────────────────────────────────
export interface FacilitiesDashboard {
  open_tickets: number;
  overdue_tickets: number;
  tickets_by_priority: { label: string; value: number }[];
  assets_total: number;
  assets_by_status: { label: string; value: number }[];
  amc_expiring: { vendor: string; category: string; amc_end: string }[];
}
export interface Asset {
  id: number; asset_code: string; asset_type: string; brand: string | null;
  model: string | null; serial_number: string | null; status: string;
  warranty_till: string | null; assigned_to: string | null; assigned_emp_id: number | null;
}
export interface Vendor {
  id: number; name: string; category: string; contact_person: string | null;
  phone: string | null; email: string | null; amc_start: string | null;
  amc_end: string | null; amc_value: number | null; is_active: boolean;
}
export interface MaintenanceTicket {
  id: number; ticket_code: string; title: string; category: string;
  priority: string; status: string; office_id: number; office_name: string;
  vendor_id: number | null; vendor_name: string | null; cost: number | null;
  due_date: string | null; created_at: string;
}
export interface Premise {
  office_id: number; name: string; city: string;
  headcount: number; capacity: number; utilization: number;
}
