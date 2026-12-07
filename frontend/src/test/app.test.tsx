import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { eventsApi, organizerApi, posApi, salesApi, scannerApi } from "../api/endpoints";
import { useAuth } from "../context/AuthContext";
import { EventDetailPage } from "../pages/EventDetailPage";
import { EventsPage } from "../pages/EventsPage";
import { OrganizerPage } from "../pages/OrganizerPage";
import { POSPage } from "../pages/POSPage";
import { ScannerPage } from "../pages/ScannerPage";
import type { EventItem, User } from "../types/api";

vi.mock("../api/endpoints", () => ({
  authApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), registerAttendee: vi.fn(), registerOrganizer: vi.fn() },
  eventsApi: { list: vi.fn(), get: vi.fn(), create: vi.fn(), publish: vi.fn(), cancel: vi.fn(), createTicketType: vi.fn(), attendance: vi.fn() },
  salesApi: { createBooking: vi.fn(), createPayment: vi.fn(), simulatePayment: vi.fn(), getBooking: vi.fn(), listBookings: vi.fn(), listTickets: vi.fn(), fetchQrBlob: vi.fn(), downloadTicketBlob: vi.fn() },
  posApi: { listEvents: vi.fn(), listSales: vi.fn(), createSale: vi.fn() },
  scannerApi: { listEvents: vi.fn(), listAttendance: vi.fn(), validateTicket: vi.fn() },
  organizerApi: { dashboard: vi.fn(), listStaff: vi.fn(), createStaff: vi.fn(), deactivateStaff: vi.fn(), assignEvents: vi.fn(), getBalance: vi.fn(), listPayoutAccounts: vi.fn(), createPayoutAccount: vi.fn(), listPayouts: vi.fn(), requestPayout: vi.fn() },
  adminApi: { dashboard: vi.fn(), listOrganizers: vi.fn(), approveOrganizer: vi.fn(), rejectOrganizer: vi.fn(), listPayouts: vi.fn(), approvePayout: vi.fn(), rejectPayout: vi.fn(), getSettings: vi.fn(), updateSettings: vi.fn() },
}));

vi.mock("../context/AuthContext", () => ({
  useAuth: vi.fn(),
}));

const sampleEvent: EventItem = {
  id: 1,
  organizer: 2,
  organizer_name: "Addis Live",
  title: "Jazz Night",
  description: "Live Ethio-jazz",
  category: "Music",
  venue: "Millennium Hall",
  start_time: "2027-01-10T19:00:00Z",
  end_time: "2027-01-10T23:00:00Z",
  status: "published",
  image: null,
  ticket_types: [
    {
      id: 10,
      event: 1,
      name: "GA",
      description: "General",
      price: "500.00",
      total_quantity: 100,
      sold: 10,
      remaining: 90,
      max_per_purchase: 5,
      sale_start: "2026-01-01T00:00:00Z",
      sale_end: "2027-01-10T18:00:00Z",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
  ],
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

function mockUser(role: User["role"], approved = false) {
  vi.mocked(useAuth).mockReturnValue({
    user: {
      id: 1,
      email: `${role}@test.com`,
      full_name: "Test User",
      phone: "",
      role,
      is_active: true,
      date_joined: "2026-01-01T00:00:00Z",
      organizer_profile: approved
        ? {
            id: 1,
            organization_name: "Org",
            description: "",
            phone: "",
            status: "approved",
            rejection_reason: "",
            reviewed_at: null,
            created_at: "2026-01-01T00:00:00Z",
          }
        : undefined,
    },
    loading: false,
    login: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  });
}

describe("Frontend Flows", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders event browsing and handles API errors", async () => {
    mockUser("attendee");
    vi.mocked(eventsApi.list).mockResolvedValueOnce({
      count: 1,
      next: null,
      previous: null,
      results: [sampleEvent],
    });

    render(
      <MemoryRouter>
        <EventsPage />
      </MemoryRouter>
    );

    expect(await screen.findByText("Jazz Night")).toBeInTheDocument();

    vi.mocked(eventsApi.list).mockRejectedValueOnce(new Error("Network failure"));
    await userEvent.click(screen.getByLabelText("Filter"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Network failure");
  });

  it("handles online booking and payment simulation flow", async () => {
    mockUser("attendee");
    vi.mocked(eventsApi.get).mockResolvedValue(sampleEvent);
    vi.mocked(salesApi.createBooking).mockResolvedValue({
      id: 55,
      booking_reference: "BK-ABC123",
      event: 1,
      event_title: "Jazz Night",
      event_start_time: sampleEvent.start_time,
      event_venue: sampleEvent.venue,
      buyer: 1,
      buyer_email: "attendee@test.com",
      sold_by: null,
      sold_by_email: null,
      source: "online",
      status: "pending",
      total_amount: "1000.00",
      items: [{ id: 1, ticket_type: 10, ticket_type_name: "GA", quantity: 2, unit_price: "500.00", subtotal: "1000.00" }],
      payments: [],
      tickets: [],
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    });
    vi.mocked(salesApi.createPayment).mockResolvedValue({
      id: 77,
      booking: 55,
      method: "simulated_online",
      status: "pending",
      amount: "1000.00",
      transaction_ref: "TXN-1",
      processed_at: null,
      created_at: "2026-01-01T00:00:00Z",
    });
    vi.mocked(salesApi.simulatePayment).mockResolvedValue({
      id: 77,
      booking: 55,
      method: "simulated_online",
      status: "success",
      amount: "1000.00",
      transaction_ref: "TXN-1",
      processed_at: "2026-01-01T00:01:00Z",
      created_at: "2026-01-01T00:00:00Z",
    });
    vi.mocked(salesApi.getBooking).mockResolvedValue({
      id: 55,
      booking_reference: "BK-ABC123",
      event: 1,
      event_title: "Jazz Night",
      event_start_time: sampleEvent.start_time,
      event_venue: sampleEvent.venue,
      buyer: 1,
      buyer_email: "attendee@test.com",
      sold_by: null,
      sold_by_email: null,
      source: "online",
      status: "confirmed",
      total_amount: "1000.00",
      items: [{ id: 1, ticket_type: 10, ticket_type_name: "GA", quantity: 2, unit_price: "500.00", subtotal: "1000.00" }],
      payments: [],
      tickets: [
        {
          id: 1,
          ticket_number: "TKT-1",
          qr_token: "tok1",
          status: "valid",
          event: 1,
          event_title: "Jazz Night",
          event_venue: "Millennium Hall",
          event_start_time: sampleEvent.start_time,
          ticket_type: 10,
          ticket_type_name: "GA",
          booking: 55,
          booking_reference: "BK-ABC123",
          checked_in_at: null,
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    });

    render(
      <MemoryRouter initialEntries={["/events/1"]}>
        <Routes>
          <Route path="/events/:id" element={<EventDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    const qtyInput = await screen.findByLabelText("Quantity for GA");
    await userEvent.clear(qtyInput);
    await userEvent.type(qtyInput, "2");
    await userEvent.click(screen.getByText("Reserve & Proceed to Payment"));

    expect(await screen.findByText("Booking Summary: BK-ABC123")).toBeInTheDocument();
    await userEvent.click(screen.getByText("Simulate Payment Success"));
    expect(await screen.findByText(/Payment confirmed!/)).toBeInTheDocument();
  });

  it("handles POS cash sale", async () => {
    mockUser("pos");
    vi.mocked(posApi.listEvents).mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleEvent] });
    vi.mocked(posApi.listSales).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    vi.mocked(posApi.createSale).mockResolvedValue({
      id: 88,
      booking_reference: "BK-POS1",
      event: 1,
      event_title: "Jazz Night",
      event_start_time: sampleEvent.start_time,
      event_venue: sampleEvent.venue,
      buyer: null,
      buyer_email: null,
      sold_by: 1,
      sold_by_email: "pos@test.com",
      source: "pos",
      status: "confirmed",
      total_amount: "500.00",
      items: [],
      payments: [],
      tickets: [
        {
          id: 9,
          ticket_number: "TKT-POS9",
          qr_token: "tok9",
          status: "valid",
          event: 1,
          event_title: "Jazz Night",
          event_venue: "Millennium Hall",
          event_start_time: sampleEvent.start_time,
          ticket_type: 10,
          ticket_type_name: "GA",
          booking: 88,
          booking_reference: "BK-POS1",
          checked_in_at: null,
          created_at: "2026-01-01T00:00:00Z",
        },
      ],
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    });

    render(
      <MemoryRouter>
        <POSPage />
      </MemoryRouter>
    );

    const qtyInput = await screen.findByLabelText("POS quantity for GA");
    await userEvent.clear(qtyInput);
    await userEvent.type(qtyInput, "1");
    await userEvent.click(screen.getByText("Confirm Cash Sale"));

    expect(await screen.findByText(/Cash sale recorded: BK-POS1/)).toBeInTheDocument();
  });

  it("displays scanner validation states", async () => {
    mockUser("scanner");
    vi.mocked(scannerApi.listEvents).mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleEvent] });
    vi.mocked(scannerApi.listAttendance).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    vi.mocked(scannerApi.validateTicket)
      .mockResolvedValueOnce({
        result: "valid",
        checked_in_at: "2026-01-01T12:00:00Z",
        ticket: { id: 1, ticket_number: "TKT-1", ticket_type: "GA", event_id: 1, event_title: "Jazz Night", status: "used" },
      })
      .mockResolvedValueOnce({
        result: "already_used",
        checked_in_at: "2026-01-01T12:00:00Z",
        ticket: { id: 1, ticket_number: "TKT-1", ticket_type: "GA", event_id: 1, event_title: "Jazz Night", status: "used" },
      });

    render(
      <MemoryRouter>
        <ScannerPage />
      </MemoryRouter>
    );

    const input = await screen.findByPlaceholderText("Scan QR token or enter TKT-...");
    await userEvent.type(input, "tok1");
    await userEvent.click(screen.getByText("Validate & Check In"));
    expect(await screen.findByText("VALID — CHECKED IN")).toBeInTheDocument();

    await userEvent.type(input, "tok1");
    await userEvent.click(screen.getByText("Validate & Check In"));
    expect(await screen.findByText("ALREADY USED")).toBeInTheDocument();
  });

  it("submits organizer payout request", async () => {
    mockUser("organizer", true);
    vi.mocked(organizerApi.dashboard).mockResolvedValue({
      role: "organizer",
      total_events: 1,
      tickets_sold: 10,
      online_sales: 5,
      pos_sales: 5,
      gross_revenue: "1000.00",
      platform_fees: "50.00",
      net_payable: "950.00",
      pending_payouts: "0.00",
      approved_payouts: "0.00",
      available_balance: "950.00",
    });
    vi.mocked(eventsApi.list).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    vi.mocked(organizerApi.listStaff).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    vi.mocked(salesApi.listBookings).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    vi.mocked(organizerApi.getBalance).mockResolvedValue({
      gross: "1000.00",
      fees: "50.00",
      net: "950.00",
      approved_payouts: "0.00",
      pending_payouts: "0.00",
      available: "950.00",
    });
    vi.mocked(organizerApi.listPayoutAccounts).mockResolvedValue([
      {
        id: 3,
        account_type: "bank",
        bank_or_provider: "CBE",
        account_name: "Org",
        account_number: "1234",
        is_default: true,
        created_at: "2026-01-01T00:00:00Z",
      },
    ]);
    vi.mocked(organizerApi.listPayouts).mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    vi.mocked(organizerApi.requestPayout).mockResolvedValue({
      id: 1,
      organizer: 1,
      organizer_email: "org@test.com",
      organization_name: "Org",
      payout_account: 3,
      payout_account_detail: {
        id: 3,
        account_type: "bank",
        bank_or_provider: "CBE",
        account_name: "Org",
        account_number: "1234",
        is_default: true,
        created_at: "2026-01-01T00:00:00Z",
      },
      amount: "200.00",
      status: "pending",
      admin_notes: "",
      reviewed_by: null,
      reviewed_at: null,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    });

    render(
      <MemoryRouter>
        <OrganizerPage />
      </MemoryRouter>
    );

    await userEvent.click(await screen.findByText("Payouts"));
    const amountInput = await screen.findByLabelText("Amount");
    await userEvent.type(amountInput, "200.00");
    await userEvent.click(screen.getByText("Submit Payout Request"));

    await waitFor(() => {
      expect(organizerApi.requestPayout).toHaveBeenCalledWith({
        payout_account: 3,
        amount: "200.00",
      });
    });
  });
});
