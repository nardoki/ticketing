import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, XCircle } from "lucide-react";
import { extractApiError } from "../api/client";
import { scannerApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Input } from "../components/Input";
import { Spinner } from "../components/Spinner";
import { Table, type Column } from "../components/Table";
import type { CheckInRecord, EventItem, ScanResultType, ValidateTicketResponse } from "../types/api";

const RESULT_STYLE: Record<ScanResultType, { bg: string; title: string }> = {
  valid: { bg: "bg-emerald-50 border-emerald-300 text-emerald-900", title: "VALID — CHECKED IN" },
  already_used: { bg: "bg-amber-50 border-amber-300 text-amber-900", title: "ALREADY USED" },
  invalid: { bg: "bg-red-50 border-red-300 text-red-900", title: "INVALID TICKET" },
  wrong_event: { bg: "bg-red-50 border-red-300 text-red-900", title: "WRONG EVENT" },
  cancelled: { bg: "bg-red-50 border-red-300 text-red-900", title: "CANCELLED TICKET" },
};

export function ScannerPage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [attendance, setAttendance] = useState<CheckInRecord[]>([]);
  const [tokenInput, setTokenInput] = useState("");
  const [scanResult, setScanResult] = useState<ValidateTicketResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [validating, setValidating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [evRes, attRes] = await Promise.all([
        scannerApi.listEvents(),
        scannerApi.listAttendance(),
      ]);
      setEvents(evRes.results);
      setAttendance(attRes.results);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleValidate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tokenInput.trim()) return;
    setError(null);
    setValidating(true);
    try {
      const res = await scannerApi.validateTicket({ qr_token: tokenInput.trim() });
      setScanResult(res);
      setTokenInput("");
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setValidating(false);
    }
  };

  const columns: Column<CheckInRecord>[] = [
    { header: "Ticket", key: "ticket", render: (c) => <span className="font-mono">{c.ticket_number}</span> },
    { header: "Tier", key: "tier", render: (c) => c.ticket_type_name },
    { header: "Event", key: "event", render: (c) => c.event_title },
    { header: "Scanned At", key: "at", render: (c) => new Date(c.scanned_at).toLocaleString() },
  ];

  if (loading && events.length === 0) return <Spinner label="Loading scanner..." />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Gate Ticket Scanner</h1>
      <p className="text-sm text-slate-500">
        Assigned events: {events.length > 0 ? events.map((e) => e.title).join(", ") : "None"}
      </p>

      <ErrorAlert message={error} />

      <form onSubmit={(e) => void handleValidate(e)} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <Input
            label="QR Token or Ticket Number"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="Scan QR token or enter TKT-..."
          />
        </div>
        <Button type="submit" loading={validating}>
          Validate & Check In
        </Button>
      </form>

      {scanResult && (
        <div className={`rounded-xl border-2 p-6 ${RESULT_STYLE[scanResult.result].bg}`}>
          <div className="flex items-center gap-3">
            {scanResult.result === "valid" ? (
              <CheckCircle2 className="h-8 w-8 shrink-0" />
            ) : (
              <XCircle className="h-8 w-8 shrink-0" />
            )}
            <div>
              <h2 className="text-xl font-bold">{RESULT_STYLE[scanResult.result].title}</h2>
              {scanResult.ticket && (
                <p className="text-sm mt-1">
                  {scanResult.ticket.ticket_number} — {scanResult.ticket.ticket_type} ({scanResult.ticket.event_title})
                </p>
              )}
              {scanResult.checked_in_at && (
                <p className="text-xs mt-1">
                  Checked in at: {new Date(scanResult.checked_in_at).toLocaleString()}
                </p>
              )}
            </div>
          </div>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="text-lg font-bold text-slate-900">Recent Attendance</h2>
        <Table columns={columns} data={attendance} rowKey={(c) => c.id} emptyMessage="No check-ins recorded yet." />
      </div>
    </div>
  );
}
