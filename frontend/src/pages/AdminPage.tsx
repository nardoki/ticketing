import React, { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../api/client";
import { adminApi, eventsApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Input } from "../components/Input";
import { Spinner } from "../components/Spinner";
import { StatCard } from "../components/StatCard";
import { Table, type Column } from "../components/Table";
import type { AdminDashboard, AdminOrganizer, EventItem, PayoutRequest } from "../types/api";

type AdminTab = "overview" | "organizers" | "payouts" | "events" | "settings";

export function AdminPage() {
  const [tab, setTab] = useState<AdminTab>("overview");
  const [dashboard, setDashboard] = useState<AdminDashboard | null>(null);
  const [organizers, setOrganizers] = useState<AdminOrganizer[]>([]);
  const [payouts, setPayouts] = useState<PayoutRequest[]>([]);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [feePercent, setFeePercent] = useState("5.00");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [dash, orgRes, payRes, evRes, settings] = await Promise.all([
        adminApi.dashboard(),
        adminApi.listOrganizers(),
        adminApi.listPayouts(),
        eventsApi.list({ all: true }),
        adminApi.getSettings(),
      ]);
      setDashboard(dash);
      setOrganizers(orgRes.results);
      setPayouts(payRes.results);
      setEvents(evRes.results);
      setFeePercent(settings.platform_fee_percent);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await adminApi.updateSettings(feePercent);
      await loadAll();
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  const orgColumns: Column<AdminOrganizer>[] = [
    { header: "Organization", key: "org", render: (o) => <span className="font-semibold">{o.organization_name}</span> },
    { header: "Contact", key: "email", render: (o) => `${o.full_name} (${o.email})` },
    { header: "Status", key: "status", render: (o) => <span className="uppercase text-xs font-bold">{o.status}</span> },
    {
      header: "Actions",
      key: "actions",
      render: (o) =>
        o.status === "pending" ? (
          <div className="flex gap-2">
            <Button size="sm" onClick={() => void adminApi.approveOrganizer(o.id).then(loadAll).catch((err) => setError(extractApiError(err)))}>
              Approve
            </Button>
            <Button size="sm" variant="danger" onClick={() => void adminApi.rejectOrganizer(o.id, "Does not meet criteria").then(loadAll).catch((err) => setError(extractApiError(err)))}>
              Reject
            </Button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">Reviewed</span>
        ),
    },
  ];

  const payoutColumns: Column<PayoutRequest>[] = [
    { header: "ID", key: "id", render: (p) => `#${p.id}` },
    { header: "Organizer", key: "org", render: (p) => p.organization_name },
    { header: "Amount", key: "amt", render: (p) => p.amount },
    { header: "Status", key: "st", render: (p) => <span className="uppercase text-xs font-bold">{p.status}</span> },
    {
      header: "Actions",
      key: "actions",
      render: (p) =>
        p.status === "pending" ? (
          <div className="flex gap-2">
            <Button size="sm" onClick={() => void adminApi.approvePayout(p.id, "Approved by admin").then(loadAll).catch((err) => setError(extractApiError(err)))}>
              Approve
            </Button>
            <Button size="sm" variant="danger" onClick={() => void adminApi.rejectPayout(p.id, "Rejected by admin").then(loadAll).catch((err) => setError(extractApiError(err)))}>
              Reject
            </Button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">{p.admin_notes || "Reviewed"}</span>
        ),
    },
  ];

  const eventColumns: Column<EventItem>[] = [
    { header: "Title", key: "title", render: (e) => e.title },
    { header: "Organizer", key: "org", render: (e) => e.organizer_name },
    { header: "Category", key: "cat", render: (e) => e.category },
    { header: "Status", key: "st", render: (e) => <span className="uppercase text-xs font-bold">{e.status}</span> },
  ];

  if (loading && !dashboard) return <Spinner label="Loading admin console..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-slate-900">Admin Console</h1>
        <div className="flex flex-wrap gap-2">
          {(["overview", "organizers", "payouts", "events", "settings"] as AdminTab[]).map((t) => (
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
          <StatCard label="Organizers" value={dashboard.total_organizers} />
          <StatCard label="Events" value={dashboard.total_events} />
          <StatCard label="Tickets Sold" value={dashboard.tickets_sold} />
          <StatCard label="Total Revenue" value={dashboard.total_revenue} />
          <StatCard label="Platform Fees" value={dashboard.total_fees} />
        </div>
      )}

      {tab === "organizers" && (
        <Table columns={orgColumns} data={organizers} rowKey={(o) => o.id} emptyMessage="No organizer applications." />
      )}

      {tab === "payouts" && (
        <Table columns={payoutColumns} data={payouts} rowKey={(p) => p.id} emptyMessage="No payout requests." />
      )}

      {tab === "events" && (
        <Table columns={eventColumns} data={events} rowKey={(e) => e.id} emptyMessage="No events found." />
      )}

      {tab === "settings" && (
        <form onSubmit={(e) => void handleSaveSettings(e)} className="max-w-md rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <h2 className="font-bold text-slate-900">Platform Fee Settings</h2>
          <Input
            label="Platform Fee (%)"
            type="number"
            step="0.01"
            min="0"
            max="100"
            required
            value={feePercent}
            onChange={(e) => setFeePercent(e.target.value)}
          />
          <Button type="submit">Update Fee</Button>
        </form>
      )}
    </div>
  );
}
