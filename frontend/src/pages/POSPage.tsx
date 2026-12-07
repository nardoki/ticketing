import { useCallback, useEffect, useState } from "react";
import { CheckCircle2 } from "lucide-react";
import { extractApiError } from "../api/client";
import { posApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Spinner } from "../components/Spinner";
import { Table, type Column } from "../components/Table";
import type { Booking, EventItem } from "../types/api";

export function POSPage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [sales, setSales] = useState<Booking[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<number | null>(null);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [receipt, setReceipt] = useState<Booking | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [evRes, salesRes] = await Promise.all([posApi.listEvents(), posApi.listSales()]);
      setEvents(evRes.results);
      setSales(salesRes.results);
      if (evRes.results.length > 0 && selectedEventId === null) {
        setSelectedEventId(evRes.results[0].id);
      }
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [selectedEventId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const selectedEvent = events.find((e) => e.id === selectedEventId) ?? null;

  const handleConfirmCashSale = async () => {
    if (!selectedEvent) return;
    const items = Object.entries(quantities)
      .filter(([, qty]) => qty > 0)
      .map(([ttId, qty]) => ({ ticket_type: Number(ttId), quantity: qty }));
    if (items.length === 0) {
      setError("Select at least one ticket to sell.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const created = await posApi.createSale({ event: selectedEvent.id, items });
      setReceipt(created);
      setQuantities({});
      await loadData();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const saleColumns: Column<Booking>[] = [
    { header: "Ref", key: "ref", render: (b) => <span className="font-mono">{b.booking_reference}</span> },
    { header: "Event", key: "event", render: (b) => b.event_title },
    { header: "Amount", key: "total", render: (b) => b.total_amount },
    { header: "Tickets", key: "tickets", render: (b) => b.tickets.length },
    { header: "Sold At", key: "created", render: (b) => new Date(b.created_at).toLocaleString() },
  ];

  if (loading && events.length === 0) return <Spinner label="Loading POS terminal..." />;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">POS Cash Terminal</h1>
      <ErrorAlert message={error} />

      {events.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-500">
          No published events are assigned to your POS account.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <div>
              <label className="block text-sm font-medium text-slate-700">Assigned Event</label>
              <select
                value={selectedEventId ?? ""}
                onChange={(e) => {
                  setSelectedEventId(Number(e.target.value));
                  setQuantities({});
                }}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                {events.map((ev) => (
                  <option key={ev.id} value={ev.id}>
                    {ev.title}
                  </option>
                ))}
              </select>
            </div>

            {selectedEvent && (
              <div className="divide-y divide-slate-100">
                {selectedEvent.ticket_types.map((tt) => (
                  <div key={tt.id} className="flex items-center justify-between py-3">
                    <div>
                      <p className="font-semibold text-slate-900">{tt.name}</p>
                      <p className="text-xs text-slate-500">
                        Price: {tt.price} | Remaining: {tt.remaining}
                      </p>
                    </div>
                    <input
                      type="number"
                      min={0}
                      max={Math.min(tt.remaining, tt.max_per_purchase)}
                      value={quantities[tt.id] ?? 0}
                      onChange={(e) =>
                        setQuantities((prev) => ({
                          ...prev,
                          [tt.id]: Math.max(0, Number(e.target.value)),
                        }))
                      }
                      aria-label={`POS quantity for ${tt.name}`}
                      className="w-20 rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                    />
                  </div>
                ))}
              </div>
            )}

            <Button loading={submitting} onClick={() => void handleConfirmCashSale()} className="w-full">
              Confirm Cash Sale
            </Button>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-bold text-slate-900">Latest Receipt</h2>
            {receipt ? (
              <div className="mt-3 space-y-3 text-sm">
                <div className="flex items-center gap-2 text-emerald-700 font-medium">
                  <CheckCircle2 className="h-5 w-5" />
                  <span>Cash sale recorded: {receipt.booking_reference}</span>
                </div>
                <p>
                  Total Collected: <span className="font-bold">{receipt.total_amount}</span>
                </p>
                <div className="rounded-lg bg-slate-50 p-3 space-y-1">
                  <p className="font-semibold text-slate-700">Issued Tickets:</p>
                  {receipt.tickets.map((t) => (
                    <div key={t.id} className="flex justify-between font-mono text-xs">
                      <span>{t.ticket_number}</span>
                      <span>{t.ticket_type_name}</span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="mt-3 text-sm text-slate-500">Complete a cash sale to view the receipt.</p>
            )}
          </div>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="text-lg font-bold text-slate-900">My POS Sales History</h2>
        <Table columns={saleColumns} data={sales} rowKey={(b) => b.id} emptyMessage="No POS sales recorded yet." />
      </div>
    </div>
  );
}
