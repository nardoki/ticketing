import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../api/client";
import { salesApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Pagination } from "../components/Pagination";
import { Spinner } from "../components/Spinner";
import { Table, type Column } from "../components/Table";
import type { Booking } from "../types/api";

export function MyBookingsPage() {
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await salesApi.listBookings(page);
      setBookings(data.results);
      setCount(data.count);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    void loadBookings();
  }, [loadBookings]);

  const handlePay = async (booking: Booking, result: "success" | "failed") => {
    setError(null);
    setBusyId(booking.id);
    try {
      const pending = booking.payments.find((p) => p.status === "pending");
      const payment = pending ?? (await salesApi.createPayment(booking.id));
      await salesApi.simulatePayment(payment.id, result);
      await loadBookings();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setBusyId(null);
    }
  };

  const columns: Column<Booking>[] = [
    { header: "Ref", key: "ref", render: (b) => <span className="font-mono font-medium">{b.booking_reference}</span> },
    { header: "Event", key: "event", render: (b) => b.event_title },
    { header: "Total", key: "total", render: (b) => b.total_amount },
    {
      header: "Status",
      key: "status",
      render: (b) => (
        <span className="inline-block rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold uppercase text-slate-700">
          {b.status}
        </span>
      ),
    },
    { header: "Created", key: "created", render: (b) => new Date(b.created_at).toLocaleString() },
    {
      header: "Actions",
      key: "actions",
      render: (b) =>
        b.status === "pending" ? (
          <div className="flex gap-2">
            <Button
              size="sm"
              loading={busyId === b.id}
              onClick={() => void handlePay(b, "success")}
            >
              Pay Success
            </Button>
            <Button
              size="sm"
              variant="danger"
              loading={busyId === b.id}
              onClick={() => void handlePay(b, "failed")}
            >
              Fail
            </Button>
          </div>
        ) : (
          <span className="text-xs text-slate-400">{b.tickets.length} ticket(s)</span>
        ),
    },
  ];

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">My Bookings</h1>
      <ErrorAlert message={error} />
      {loading ? (
        <Spinner label="Loading bookings..." />
      ) : (
        <>
          <Table columns={columns} data={bookings} rowKey={(b) => b.id} emptyMessage="You have no bookings yet." />
          <Pagination page={page} totalCount={count} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
