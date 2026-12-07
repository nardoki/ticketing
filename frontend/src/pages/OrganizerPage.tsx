import React, { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../api/client";
import { eventsApi, organizerApi, salesApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Input } from "../components/Input";
import { Modal } from "../components/Modal";
import { Spinner } from "../components/Spinner";
import { StatCard } from "../components/StatCard";
import { Table, type Column } from "../components/Table";
import { useAuth } from "../context/AuthContext";
import type {
  Booking,
  EventAttendanceStats,
  EventItem,
  OrganizerBalance,
  OrganizerDashboard,
  PayoutAccount,
  PayoutRequest,
  StaffMember,
} from "../types/api";

type OrgTab = "overview" | "events" | "staff" | "sales" | "payouts";

export function OrganizerPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<OrgTab>("overview");
  const [dashboard, setDashboard] = useState<OrganizerDashboard | null>(null);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [balance, setBalance] = useState<OrganizerBalance | null>(null);
  const [payoutAccounts, setPayoutAccounts] = useState<PayoutAccount[]>([]);
  const [payouts, setPayouts] = useState<PayoutRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Modals
  const [showEventModal, setShowEventModal] = useState(false);
  const [evTitle, setEvTitle] = useState("");
  const [evCategory, setEvCategory] = useState("Music");
  const [evVenue, setEvVenue] = useState("");
  const [evDesc, setEvDesc] = useState("");
  const [evStart, setEvStart] = useState("");
  const [evEnd, setEvEnd] = useState("");

  const [ttEventId, setTtEventId] = useState<number | null>(null);
  const [ttName, setTtName] = useState("");
  const [ttPrice, setTtPrice] = useState("100.00");
  const [ttQty, setTtQty] = useState("50");
  const [ttMax, setTtMax] = useState("5");

  const [attendanceModal, setAttendanceModal] = useState<EventAttendanceStats | null>(null);

  // Staff form
  const [stEmail, setStEmail] = useState("");
  const [stName, setStName] = useState("");
  const [stRole, setStRole] = useState<"pos" | "scanner">("pos");
  const [stPass, setStPass] = useState("");
  const [assignStaffId, setAssignStaffId] = useState<number | null>(null);
  const [assignEventId, setAssignEventId] = useState<number | null>(null);

  // Payout forms
  const [accType, setAccType] = useState<"bank" | "mobile_money">("bank");
  const [accProvider, setAccProvider] = useState("");
  const [accName, setAccName] = useState("");
  const [accNumber, setAccNumber] = useState("");
  const [payoutAccId, setPayoutAccId] = useState<number | null>(null);
  const [payoutAmount, setPayoutAmount] = useState("");

  const isApproved = user?.organizer_profile?.status === "approved";

  const loadAll = useCallback(async () => {
    if (!isApproved) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [dash, evRes, stRes, bkRes, bal, accs, payRes] = await Promise.all([
        organizerApi.dashboard(),
        eventsApi.list({ mine: true }),
        organizerApi.listStaff(),
        salesApi.listBookings(),
        organizerApi.getBalance(),
        organizerApi.listPayoutAccounts(),
        organizerApi.listPayouts(),
      ]);
      setDashboard(dash);
      setEvents(evRes.results);
      setStaff(stRes.results);
      setBookings(bkRes.results);
      setBalance(bal);
      setPayoutAccounts(accs);
      setPayouts(payRes.results);
      if (accs.length > 0 && payoutAccId === null) {
        setPayoutAccId(accs[0].id);
      }
      if (evRes.results.length > 0 && assignEventId === null) {
        setAssignEventId(evRes.results[0].id);
      }
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [isApproved, payoutAccId, assignEventId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  if (!isApproved) {
    return (
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-6 text-amber-900">
        <h1 className="text-xl font-bold">Organizer Account Status: {user?.organizer_profile?.status ?? "pending"}</h1>
        <p className="mt-2 text-sm">
          Your organizer account must be approved by an administrator before you can manage events, staff, or payouts.
        </p>
      </div>
    );
  }

  const handleCreateEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await eventsApi.create({
        title: evTitle,
        category: evCategory,
        venue: evVenue,
        description: evDesc,
        start_time: new Date(evStart).toISOString(),
        end_time: new Date(evEnd).toISOString(),
      });
      setShowEventModal(false);
      setEvTitle("");
      setEvVenue("");
      setEvDesc("");
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleAddTicketType = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ttEventId) return;
    setError(null);
    const now = new Date();
    const nextMonth = new Date(now.getTime() + 30 * 24 * 60 * 60 * 1000);
    try {
      await eventsApi.createTicketType(ttEventId, {
        name: ttName,
        price: ttPrice,
        total_quantity: Number(ttQty),
        max_per_purchase: Number(ttMax),
        sale_start: now.toISOString(),
        sale_end: nextMonth.toISOString(),
      });
      setTtEventId(null);
      setTtName("");
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleCreateStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await organizerApi.createStaff({
        email: stEmail,
        full_name: stName,
        role: stRole,
        password: stPass,
      });
      setStEmail("");
      setStName("");
      setStPass("");
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleAssignEvent = async () => {
    if (!assignStaffId || !assignEventId) return;
    setError(null);
    try {
      await organizerApi.assignEvents(assignStaffId, [assignEventId]);
      setAssignStaffId(null);
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleCreatePayoutAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await organizerApi.createPayoutAccount({
        account_type: accType,
        bank_or_provider: accProvider,
        account_name: accName,
        account_number: accNumber,
        is_default: true,
      });
      setAccProvider("");
      setAccName("");
      setAccNumber("");
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const handleRequestPayout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payoutAccId) {
      setError("Please add a payout account first.");
      return;
    }
    setError(null);
    try {
      await organizerApi.requestPayout({
        payout_account: payoutAccId,
        amount: payoutAmount,
      });
      setPayoutAmount("");
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const eventColumns: Column<EventItem>[] = [
    { header: "Title", key: "title", render: (ev) => <span className="font-semibold">{ev.title}</span> },
    { header: "Category", key: "cat", render: (ev) => ev.category },
    { header: "Status", key: "status", render: (ev) => <span className="uppercase text-xs font-bold">{ev.status}</span> },
    { header: "Tiers", key: "tiers", render: (ev) => ev.ticket_types.map((t) => `${t.name} (${t.remaining}/${t.total_quantity})`).join(", ") || "None" },
    {
      header: "Actions",
      key: "actions",
      render: (ev) => (
        <div className="flex flex-wrap gap-2">
          {ev.status === "draft" && (
            <Button size="sm" onClick={() => void eventsApi.publish(ev.id).then(loadAll).catch((err) => setError(extractApiError(err)))}>
              Publish
            </Button>
          )}
          {ev.status !== "cancelled" && (
            <>
              <Button size="sm" variant="secondary" onClick={() => setTtEventId(ev.id)}>
                + Ticket Tier
              </Button>
              <Button size="sm" variant="danger" onClick={() => void eventsApi.cancel(ev.id).then(loadAll).catch((err) => setError(extractApiError(err)))}>
                Cancel
              </Button>
            </>
          )}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => void eventsApi.attendance(ev.id).then(setAttendanceModal).catch((err) => setError(extractApiError(err)))}
          >
            Attendance
          </Button>
        </div>
      ),
    },
  ];

  const staffColumns: Column<StaffMember>[] = [
    { header: "Name", key: "name", render: (s) => s.full_name },
    { header: "Email", key: "email", render: (s) => s.email },
    { header: "Role", key: "role", render: (s) => s.role.toUpperCase() },
    { header: "Active", key: "active", render: (s) => (s.is_active ? "Yes" : "No") },
    { header: "Assigned Events", key: "events", render: (s) => s.assigned_event_ids.join(", ") || "None" },
    {
      header: "Actions",
      key: "actions",
      render: (s) => (
        <div className="flex gap-2">
          <Button size="sm" variant="secondary" onClick={() => setAssignStaffId(s.id)}>
            Assign Event
          </Button>
          {s.is_active && (
            <Button size="sm" variant="danger" onClick={() => void organizerApi.deactivateStaff(s.id).then(loadAll).catch((err) => setError(extractApiError(err)))}>
              Deactivate
            </Button>
          )}
        </div>
      ),
    },
  ];

  const bookingColumns: Column<Booking>[] = [
    { header: "Ref", key: "ref", render: (b) => <span className="font-mono">{b.booking_reference}</span> },
    { header: "Event", key: "ev", render: (b) => b.event_title },
    { header: "Source", key: "src", render: (b) => b.source.toUpperCase() },
    { header: "Status", key: "st", render: (b) => b.status.toUpperCase() },
    { header: "Total", key: "tot", render: (b) => b.total_amount },
  ];

  const payoutColumns: Column<PayoutRequest>[] = [
    { header: "ID", key: "id", render: (p) => `#${p.id}` },
    { header: "Amount", key: "amt", render: (p) => p.amount },
    { header: "Account", key: "acc", render: (p) => `${p.payout_account_detail.bank_or_provider} (${p.payout_account_detail.account_number})` },
    { header: "Status", key: "st", render: (p) => <span className="uppercase font-bold text-xs">{p.status}</span> },
    { header: "Admin Notes", key: "notes", render: (p) => p.admin_notes || "—" },
  ];

  if (loading && !dashboard) return <Spinner label="Loading organizer portal..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">Organizer Portal</h1>
        <div className="flex flex-wrap gap-2">
          {(["overview", "events", "staff", "sales", "payouts"] as OrgTab[]).map((t) => (
            <Button
              key={t}
              size="sm"
              variant={tab === t ? "primary" : "secondary"}
              onClick={() => setTab(t)}
            >
              {t.charAt(0).toUpperCase() + t.slice(1)}
            </Button>
          ))}
        </div>
      </div>

      <ErrorAlert message={error} />

      {tab === "overview" && dashboard && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <StatCard label="Events" value={dashboard.total_events} />
          <StatCard label="Tickets Sold" value={dashboard.tickets_sold} />
          <StatCard label="Gross Revenue" value={dashboard.gross_revenue} />
          <StatCard label="Platform Fees" value={dashboard.platform_fees} />
          <StatCard label="Available Balance" value={dashboard.available_balance} />
        </div>
      )}

      {tab === "events" && (
        <div className="space-y-4">
          <div className="flex justify-end">
            <Button onClick={() => setShowEventModal(true)}>+ Create Event</Button>
          </div>
          <Table columns={eventColumns} data={events} rowKey={(e) => e.id} emptyMessage="No events created yet." />
        </div>
      )}

      {tab === "staff" && (
        <div className="space-y-6">
          <form onSubmit={(e) => void handleCreateStaff(e)} className="rounded-xl border border-slate-200 bg-white p-4 grid grid-cols-1 gap-3 sm:grid-cols-5 items-end">
            <Input label="Full Name" required value={stName} onChange={(e) => setStName(e.target.value)} />
            <Input label="Email" type="email" required value={stEmail} onChange={(e) => setStEmail(e.target.value)} />
            <div className="space-y-1">
              <label className="block text-sm font-medium text-slate-700">Role</label>
              <select value={stRole} onChange={(e) => setStRole(e.target.value as "pos" | "scanner")} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="pos">POS</option>
                <option value="scanner">Scanner</option>
              </select>
            </div>
            <Input label="Password" type="password" minLength={8} required value={stPass} onChange={(e) => setStPass(e.target.value)} />
            <Button type="submit">Create Staff</Button>
          </form>
          <Table columns={staffColumns} data={staff} rowKey={(s) => s.id} emptyMessage="No staff accounts yet." />
        </div>
      )}

      {tab === "sales" && (
        <Table columns={bookingColumns} data={bookings} rowKey={(b) => b.id} emptyMessage="No bookings yet." />
      )}

      {tab === "payouts" && balance && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <StatCard label="Gross" value={balance.gross} />
            <StatCard label="Fees" value={balance.fees} />
            <StatCard label="Net" value={balance.net} />
            <StatCard label="Approved" value={balance.approved_payouts} />
            <StatCard label="Pending" value={balance.pending_payouts} />
            <StatCard label="Available" value={balance.available} />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <form onSubmit={(e) => void handleCreatePayoutAccount(e)} className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h2 className="font-bold text-slate-900">Add Payout Account</h2>
              <select value={accType} onChange={(e) => setAccType(e.target.value as "bank" | "mobile_money")} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                <option value="bank">Bank Transfer</option>
                <option value="mobile_money">Mobile Money</option>
              </select>
              <Input label="Bank / Provider" required value={accProvider} onChange={(e) => setAccProvider(e.target.value)} />
              <Input label="Account Name" required value={accName} onChange={(e) => setAccName(e.target.value)} />
              <Input label="Account Number" required value={accNumber} onChange={(e) => setAccNumber(e.target.value)} />
              <Button type="submit">Save Account</Button>
            </form>

            <form onSubmit={(e) => void handleRequestPayout(e)} className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <h2 className="font-bold text-slate-900">Request Payout</h2>
              <div className="space-y-1">
                <label className="block text-sm font-medium text-slate-700">Payout Account</label>
                <select value={payoutAccId ?? ""} onChange={(e) => setPayoutAccId(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
                  {payoutAccounts.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.bank_or_provider} - {a.account_number}
                    </option>
                  ))}
                </select>
              </div>
              <Input label="Amount" type="number" step="0.01" min="0.01" required value={payoutAmount} onChange={(e) => setPayoutAmount(e.target.value)} />
              <Button type="submit">Submit Payout Request</Button>
            </form>
          </div>

          <Table columns={payoutColumns} data={payouts} rowKey={(p) => p.id} emptyMessage="No payout requests yet." />
        </div>
      )}

      <Modal open={showEventModal} title="Create Event" onClose={() => setShowEventModal(false)}>
        <form onSubmit={(e) => void handleCreateEvent(e)} className="space-y-3">
          <Input label="Title" required value={evTitle} onChange={(e) => setEvTitle(e.target.value)} />
          <Input label="Category" required value={evCategory} onChange={(e) => setEvCategory(e.target.value)} />
          <Input label="Venue" required value={evVenue} onChange={(e) => setEvVenue(e.target.value)} />
          <Input label="Description" value={evDesc} onChange={(e) => setEvDesc(e.target.value)} />
          <Input label="Start Time" type="datetime-local" required value={evStart} onChange={(e) => setEvStart(e.target.value)} />
          <Input label="End Time" type="datetime-local" required value={evEnd} onChange={(e) => setEvEnd(e.target.value)} />
          <Button type="submit" className="w-full">Create Draft Event</Button>
        </form>
      </Modal>

      <Modal open={ttEventId !== null} title="Add Ticket Tier" onClose={() => setTtEventId(null)}>
        <form onSubmit={(e) => void handleAddTicketType(e)} className="space-y-3">
          <Input label="Tier Name" required value={ttName} onChange={(e) => setTtName(e.target.value)} />
          <Input label="Price" type="number" step="0.01" required value={ttPrice} onChange={(e) => setTtPrice(e.target.value)} />
          <Input label="Total Quantity" type="number" min="1" required value={ttQty} onChange={(e) => setTtQty(e.target.value)} />
          <Input label="Max Per Purchase" type="number" min="1" required value={ttMax} onChange={(e) => setTtMax(e.target.value)} />
          <Button type="submit" className="w-full">Add Ticket Tier</Button>
        </form>
      </Modal>

      <Modal open={assignStaffId !== null} title="Assign Staff to Event" onClose={() => setAssignStaffId(null)}>
        <div className="space-y-4">
          <select value={assignEventId ?? ""} onChange={(e) => setAssignEventId(Number(e.target.value))} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm">
            {events.map((ev) => (
              <option key={ev.id} value={ev.id}>{ev.title}</option>
            ))}
          </select>
          <Button onClick={() => void handleAssignEvent()} className="w-full">Assign</Button>
        </div>
      </Modal>

      <Modal open={attendanceModal !== null} title={`Attendance: ${attendanceModal?.event_title ?? ""}`} onClose={() => setAttendanceModal(null)}>
        {attendanceModal && (
          <div className="space-y-3 text-sm">
            <p>
              Checked in: <strong>{attendanceModal.checked_in}</strong> / {attendanceModal.total_tickets}
            </p>
            <div className="divide-y divide-slate-100">
              {attendanceModal.by_ticket_type.map((t) => (
                <div key={t.id} className="flex justify-between py-2">
                  <span>{t.name}</span>
                  <span>{t.checked_in} / {t.issued} checked in</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
