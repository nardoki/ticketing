export type UserRole = "admin" | "organizer" | "attendee" | "pos" | "scanner";

export type OrganizerStatus = "pending" | "approved" | "rejected";

export interface OrganizerProfile {
  id: number;
  organization_name: string;
  description: string;
  phone: string;
  status: OrganizerStatus;
  rejection_reason: string;
  reviewed_at: string | null;
  created_at: string;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: UserRole;
  is_active: boolean;
  date_joined: string;
  organizer_profile?: OrganizerProfile;
}

export interface LoginResponse {
  access: string;
  refresh: string;
  user: User;
}

export interface AdminOrganizer {
  id: number;
  user_id: number;
  email: string;
  full_name: string;
  user_phone: string;
  organization_name: string;
  description: string;
  phone: string;
  status: OrganizerStatus;
  rejection_reason: string;
  reviewed_at: string | null;
  created_at: string;
}

export interface StaffMember {
  id: number;
  email: string;
  full_name: string;
  phone: string;
  role: "pos" | "scanner";
  is_active: boolean;
  date_joined: string;
  assigned_event_ids: number[];
}

export type EventStatus = "draft" | "published" | "cancelled";

export interface TicketType {
  id: number;
  event: number;
  name: string;
  description: string;
  price: string;
  total_quantity: number;
  sold: number;
  remaining: number;
  max_per_purchase: number;
  sale_start: string;
  sale_end: string;
  created_at: string;
  updated_at: string;
}

export interface EventItem {
  id: number;
  organizer: number;
  organizer_name: string;
  title: string;
  description: string;
  category: string;
  venue: string;
  start_time: string;
  end_time: string;
  status: EventStatus;
  image: string | null;
  ticket_types: TicketType[];
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export type BookingSource = "online" | "pos";
export type BookingStatus = "pending" | "confirmed" | "failed" | "cancelled";
export type PaymentMethod = "simulated_online" | "cash";
export type PaymentStatus = "pending" | "success" | "failed";
export type TicketStatus = "valid" | "used" | "cancelled";

export interface BookingItemLine {
  id: number;
  ticket_type: number;
  ticket_type_name: string;
  quantity: number;
  unit_price: string;
  subtotal: string;
}

export interface PaymentRecord {
  id: number;
  booking: number;
  method: PaymentMethod;
  status: PaymentStatus;
  amount: string;
  transaction_ref: string;
  processed_at: string | null;
  created_at: string;
}

export interface TicketRecord {
  id: number;
  ticket_number: string;
  qr_token: string;
  status: TicketStatus;
  event: number;
  event_title: string;
  event_venue: string;
  event_start_time: string;
  ticket_type: number;
  ticket_type_name: string;
  booking: number;
  booking_reference: string;
  checked_in_at: string | null;
  created_at: string;
}

export interface Booking {
  id: number;
  booking_reference: string;
  event: number;
  event_title: string;
  event_start_time: string;
  event_venue: string;
  buyer: number | null;
  buyer_email: string | null;
  sold_by: number | null;
  sold_by_email: string | null;
  source: BookingSource;
  status: BookingStatus;
  total_amount: string;
  items: BookingItemLine[];
  payments: PaymentRecord[];
  tickets: TicketRecord[];
  created_at: string;
  updated_at: string;
}

export type ScanResultType = "valid" | "invalid" | "already_used" | "wrong_event" | "cancelled";

export interface LimitedTicketInfo {
  id: number;
  ticket_number: string;
  ticket_type: string;
  event_id: number;
  event_title: string;
  status: TicketStatus;
}

export interface ValidateTicketResponse {
  result: ScanResultType;
  checked_in_at: string | null;
  ticket: LimitedTicketInfo | null;
}

export interface CheckInRecord {
  id: number;
  ticket: number;
  ticket_number: string;
  ticket_type_name: string;
  event: number;
  event_title: string;
  scanned_by: number;
  scanned_by_email: string;
  scanned_at: string;
}

export interface EventAttendanceStats {
  event_id: number;
  event_title: string;
  total_tickets: number;
  checked_in: number;
  remaining_to_check_in: number;
  by_ticket_type: Array<{
    id: number;
    name: string;
    total_quantity: number;
    sold_count: number;
    issued: number;
    checked_in: number;
  }>;
  recent_check_ins: CheckInRecord[];
}

export interface OrganizerBalance {
  gross: string;
  fees: string;
  net: string;
  approved_payouts: string;
  pending_payouts: string;
  available: string;
}

export interface PayoutAccount {
  id: number;
  account_type: "bank" | "mobile_money";
  bank_or_provider: string;
  account_name: string;
  account_number: string;
  is_default: boolean;
  created_at: string;
}

export type PayoutStatus = "pending" | "approved" | "rejected";

export interface PayoutRequest {
  id: number;
  organizer: number;
  organizer_email: string;
  organization_name: string;
  payout_account: number;
  payout_account_detail: PayoutAccount;
  amount: string;
  status: PayoutStatus;
  admin_notes: string;
  reviewed_by: number | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface PlatformSettings {
  platform_fee_percent: string;
  updated_at: string;
}

export interface OrganizerDashboard {
  role: "organizer";
  total_events: number;
  tickets_sold: number;
  online_sales: number;
  pos_sales: number;
  gross_revenue: string;
  platform_fees: string;
  net_payable: string;
  pending_payouts: string;
  approved_payouts: string;
  available_balance: string;
}

export interface AdminDashboard {
  role: "admin";
  total_organizers: number;
  total_events: number;
  tickets_sold: number;
  online_sales: number;
  pos_sales: number;
  total_revenue: string;
  total_fees: string;
  pending_payouts: string;
  approved_payouts: string;
  rejected_payouts: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}
