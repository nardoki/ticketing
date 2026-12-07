import { apiClient } from "./client";
import type {
  AdminDashboard,
  AdminOrganizer,
  Booking,
  CheckInRecord,
  EventAttendanceStats,
  EventItem,
  LoginResponse,
  OrganizerBalance,
  OrganizerDashboard,
  PaginatedResponse,
  PaymentRecord,
  PayoutAccount,
  PayoutRequest,
  PlatformSettings,
  StaffMember,
  TicketRecord,
  TicketType,
  User,
  ValidateTicketResponse,
} from "../types/api";

export const authApi = {
  login: async (email: string, password: string): Promise<LoginResponse> => {
    const res = await apiClient.post<LoginResponse>("/auth/login/", { email, password });
    return res.data;
  },
  registerAttendee: async (payload: {
    email: string;
    password: string;
    full_name: string;
    phone?: string;
  }): Promise<User> => {
    const res = await apiClient.post<User>("/auth/register/", payload);
    return res.data;
  },
  registerOrganizer: async (payload: {
    email: string;
    password: string;
    full_name: string;
    phone?: string;
    organization_name: string;
    description?: string;
  }): Promise<User> => {
    const res = await apiClient.post<User>("/auth/register-organizer/", payload);
    return res.data;
  },
  me: async (): Promise<User> => {
    const res = await apiClient.get<User>("/auth/me/");
    return res.data;
  },
  logout: async (refresh: string): Promise<void> => {
    await apiClient.post("/auth/logout/", { refresh });
  },
};

export const eventsApi = {
  list: async (params?: {
    search?: string;
    category?: string;
    date_from?: string;
    date_to?: string;
    page?: number;
    mine?: boolean;
    all?: boolean;
  }): Promise<PaginatedResponse<EventItem>> => {
    const res = await apiClient.get<PaginatedResponse<EventItem>>("/events/", { params });
    return res.data;
  },
  get: async (id: number): Promise<EventItem> => {
    const res = await apiClient.get<EventItem>(`/events/${id}/`);
    return res.data;
  },
  create: async (payload: {
    title: string;
    description?: string;
    category: string;
    venue: string;
    start_time: string;
    end_time: string;
  }): Promise<EventItem> => {
    const res = await apiClient.post<EventItem>("/events/", payload);
    return res.data;
  },
  update: async (
    id: number,
    payload: Partial<{
      title: string;
      description: string;
      category: string;
      venue: string;
      start_time: string;
      end_time: string;
    }>
  ): Promise<EventItem> => {
    const res = await apiClient.patch<EventItem>(`/events/${id}/`, payload);
    return res.data;
  },
  publish: async (id: number): Promise<EventItem> => {
    const res = await apiClient.post<EventItem>(`/events/${id}/publish/`);
    return res.data;
  },
  cancel: async (id: number): Promise<EventItem> => {
    const res = await apiClient.post<EventItem>(`/events/${id}/cancel/`);
    return res.data;
  },
  createTicketType: async (
    eventId: number,
    payload: {
      name: string;
      description?: string;
      price: string;
      total_quantity: number;
      max_per_purchase: number;
      sale_start: string;
      sale_end: string;
    }
  ): Promise<TicketType> => {
    const res = await apiClient.post<TicketType>(`/events/${eventId}/ticket-types/`, payload);
    return res.data;
  },
  updateTicketType: async (
    id: number,
    payload: Partial<{
      name: string;
      price: string;
      total_quantity: number;
      max_per_purchase: number;
      sale_start: string;
      sale_end: string;
    }>
  ): Promise<TicketType> => {
    const res = await apiClient.patch<TicketType>(`/ticket-types/${id}/`, payload);
    return res.data;
  },
  attendance: async (eventId: number): Promise<EventAttendanceStats> => {
    const res = await apiClient.get<EventAttendanceStats>(`/organizer/events/${eventId}/attendance/`);
    return res.data;
  },
};

export const salesApi = {
  createBooking: async (payload: {
    event: number;
    items: Array<{ ticket_type: number; quantity: number }>;
  }): Promise<Booking> => {
    const res = await apiClient.post<Booking>("/bookings/", payload);
    return res.data;
  },
  listBookings: async (page?: number): Promise<PaginatedResponse<Booking>> => {
    const res = await apiClient.get<PaginatedResponse<Booking>>("/bookings/", { params: { page } });
    return res.data;
  },
  getBooking: async (id: number): Promise<Booking> => {
    const res = await apiClient.get<Booking>(`/bookings/${id}/`);
    return res.data;
  },
  createPayment: async (bookingId: number): Promise<PaymentRecord> => {
    const res = await apiClient.post<PaymentRecord>(`/bookings/${bookingId}/payments/`);
    return res.data;
  },
  simulatePayment: async (
    paymentId: number,
    result: "success" | "failed"
  ): Promise<PaymentRecord> => {
    const res = await apiClient.post<PaymentRecord>(`/payments/${paymentId}/simulate/`, {
      result,
    });
    return res.data;
  },
  listTickets: async (page?: number): Promise<PaginatedResponse<TicketRecord>> => {
    const res = await apiClient.get<PaginatedResponse<TicketRecord>>("/tickets/", {
      params: { page },
    });
    return res.data;
  },
  fetchQrBlob: async (ticketId: number): Promise<Blob> => {
    const res = await apiClient.get<Blob>(`/tickets/${ticketId}/qr.png`, {
      responseType: "blob",
    });
    return res.data;
  },
  downloadTicketBlob: async (ticketId: number): Promise<Blob> => {
    const res = await apiClient.get<Blob>(`/tickets/${ticketId}/download/`, {
      responseType: "blob",
    });
    return res.data;
  },
};

export const posApi = {
  listEvents: async (): Promise<PaginatedResponse<EventItem>> => {
    const res = await apiClient.get<PaginatedResponse<EventItem>>("/pos/events/");
    return res.data;
  },
  listSales: async (page?: number): Promise<PaginatedResponse<Booking>> => {
    const res = await apiClient.get<PaginatedResponse<Booking>>("/pos/sales/", {
      params: { page },
    });
    return res.data;
  },
  createSale: async (payload: {
    event: number;
    items: Array<{ ticket_type: number; quantity: number }>;
  }): Promise<Booking> => {
    const res = await apiClient.post<Booking>("/pos/sales/", payload);
    return res.data;
  },
};

export const scannerApi = {
  listEvents: async (): Promise<PaginatedResponse<EventItem>> => {
    const res = await apiClient.get<PaginatedResponse<EventItem>>("/scanner/events/");
    return res.data;
  },
  validateTicket: async (payload: {
    qr_token?: string;
    ticket_number?: string;
  }): Promise<ValidateTicketResponse> => {
    const res = await apiClient.post<ValidateTicketResponse>("/tickets/validate/", payload);
    return res.data;
  },
  listAttendance: async (eventId?: number): Promise<PaginatedResponse<CheckInRecord>> => {
    const res = await apiClient.get<PaginatedResponse<CheckInRecord>>("/scanner/attendance/", {
      params: eventId ? { event: eventId } : undefined,
    });
    return res.data;
  },
};

export const organizerApi = {
  listStaff: async (): Promise<PaginatedResponse<StaffMember>> => {
    const res = await apiClient.get<PaginatedResponse<StaffMember>>("/organizer/staff/");
    return res.data;
  },
  createStaff: async (payload: {
    email: string;
    full_name: string;
    phone?: string;
    role: "pos" | "scanner";
    password: string;
  }): Promise<StaffMember> => {
    const res = await apiClient.post<StaffMember>("/organizer/staff/", payload);
    return res.data;
  },
  deactivateStaff: async (id: number): Promise<StaffMember> => {
    const res = await apiClient.delete<StaffMember>(`/organizer/staff/${id}/`);
    return res.data;
  },
  assignEvents: async (staffId: number, eventIds: number[]): Promise<StaffMember> => {
    const res = await apiClient.post<StaffMember>(`/organizer/staff/${staffId}/assign/`, {
      event_ids: eventIds,
    });
    return res.data;
  },
  unassignEvents: async (staffId: number, eventIds: number[]): Promise<StaffMember> => {
    const res = await apiClient.post<StaffMember>(`/organizer/staff/${staffId}/unassign/`, {
      event_ids: eventIds,
    });
    return res.data;
  },
  getBalance: async (): Promise<OrganizerBalance> => {
    const res = await apiClient.get<OrganizerBalance>("/organizer/balance/");
    return res.data;
  },
  listPayoutAccounts: async (): Promise<PayoutAccount[]> => {
    const res = await apiClient.get<PayoutAccount[]>("/organizer/payout-accounts/");
    return res.data;
  },
  createPayoutAccount: async (payload: {
    account_type: "bank" | "mobile_money";
    bank_or_provider: string;
    account_name: string;
    account_number: string;
    is_default?: boolean;
  }): Promise<PayoutAccount> => {
    const res = await apiClient.post<PayoutAccount>("/organizer/payout-accounts/", payload);
    return res.data;
  },
  listPayouts: async (): Promise<PaginatedResponse<PayoutRequest>> => {
    const res = await apiClient.get<PaginatedResponse<PayoutRequest>>("/organizer/payouts/");
    return res.data;
  },
  requestPayout: async (payload: {
    payout_account: number;
    amount: string;
  }): Promise<PayoutRequest> => {
    const res = await apiClient.post<PayoutRequest>("/organizer/payouts/", payload);
    return res.data;
  },
  dashboard: async (): Promise<OrganizerDashboard> => {
    const res = await apiClient.get<OrganizerDashboard>("/dashboard/");
    return res.data;
  },
};

export const adminApi = {
  listOrganizers: async (statusFilter?: string): Promise<PaginatedResponse<AdminOrganizer>> => {
    const res = await apiClient.get<PaginatedResponse<AdminOrganizer>>("/admin/organizers/", {
      params: statusFilter ? { status: statusFilter } : undefined,
    });
    return res.data;
  },
  approveOrganizer: async (id: number): Promise<AdminOrganizer> => {
    const res = await apiClient.post<AdminOrganizer>(`/admin/organizers/${id}/approve/`);
    return res.data;
  },
  rejectOrganizer: async (id: number, rejectionReason: string): Promise<AdminOrganizer> => {
    const res = await apiClient.post<AdminOrganizer>(`/admin/organizers/${id}/reject/`, {
      rejection_reason: rejectionReason,
    });
    return res.data;
  },
  listPayouts: async (statusFilter?: string): Promise<PaginatedResponse<PayoutRequest>> => {
    const res = await apiClient.get<PaginatedResponse<PayoutRequest>>("/admin/payouts/", {
      params: statusFilter ? { status: statusFilter } : undefined,
    });
    return res.data;
  },
  approvePayout: async (id: number, adminNotes: string): Promise<PayoutRequest> => {
    const res = await apiClient.post<PayoutRequest>(`/admin/payouts/${id}/approve/`, {
      admin_notes: adminNotes,
    });
    return res.data;
  },
  rejectPayout: async (id: number, adminNotes: string): Promise<PayoutRequest> => {
    const res = await apiClient.post<PayoutRequest>(`/admin/payouts/${id}/reject/`, {
      admin_notes: adminNotes,
    });
    return res.data;
  },
  getSettings: async (): Promise<PlatformSettings> => {
    const res = await apiClient.get<PlatformSettings>("/admin/settings/");
    return res.data;
  },
  updateSettings: async (platformFeePercent: string): Promise<PlatformSettings> => {
    const res = await apiClient.patch<PlatformSettings>("/admin/settings/", {
      platform_fee_percent: platformFeePercent,
    });
    return res.data;
  },
  dashboard: async (): Promise<AdminDashboard> => {
    const res = await apiClient.get<AdminDashboard>("/dashboard/");
    return res.data;
  },
};
