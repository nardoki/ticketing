import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Calendar, CheckCircle2, MapPin, XCircle } from "lucide-react";
import { extractApiError } from "../api/client";
import { eventsApi, salesApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Spinner } from "../components/Spinner";
import { useAuth } from "../context/AuthContext";
import type { Booking, EventItem, PaymentRecord } from "../types/api";

export function EventDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const [event, setEvent] = useState<EventItem | null>(null);
  const [quantities, setQuantities] = useState<Record<number, number>>({});
  const [booking, setBooking] = useState<Booking | null>(null);
  const [payment, setPayment] = useState<PaymentRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadEvent = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await eventsApi.get(Number(id));
      setEvent(data);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void loadEvent();
  }, [loadEvent]);

  const handleQtyChange = (ttId: number, val: number) => {
    setQuantities((prev) => ({ ...prev, [ttId]: Math.max(0, val) }));
  };

  const handleCreateBooking = async () => {
    if (!event) return;
    const items = Object.entries(quantities)
      .filter(([, qty]) => qty > 0)
      .map(([ttId, qty]) => ({ ticket_type: Number(ttId), quantity: qty }));

    if (items.length === 0) {
      setError("Please select at least 1 ticket.");
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const createdBooking = await salesApi.createBooking({ event: event.id, items });
      setBooking(createdBooking);
      const createdPayment = await salesApi.createPayment(createdBooking.id);
      setPayment(createdPayment);
      await loadEvent();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSimulatePayment = async (result: "success" | "failed") => {
    if (!payment) return;
    setError(null);
    setSubmitting(true);
    try {
      const updatedPayment = await salesApi.simulatePayment(payment.id, result);
      setPayment(updatedPayment);
      const refreshedBooking = await salesApi.getBooking(payment.booking);
      setBooking(refreshedBooking);
      await loadEvent();
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading && !event) return <Spinner label="Loading event details..." />;
  if (!event) return <ErrorAlert message={error || "Event not found."} />;

  return (
    <div className="space-y-6">
      <Link to="/" className="text-sm font-medium text-indigo-600 hover:underline">
        &larr; Back to Events
      </Link>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <span className="inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
          {event.category}
        </span>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">{event.title}</h1>
        <p className="mt-1 text-sm text-slate-500">Organized by {event.organizer_name}</p>
        <p className="mt-4 text-slate-700">{event.description}</p>
        <div className="mt-4 flex flex-wrap gap-6 text-sm text-slate-600">
          <span className="flex items-center gap-1.5">
            <Calendar className="h-4 w-4 text-slate-400" />
            {new Date(event.start_time).toLocaleString()} – {new Date(event.end_time).toLocaleString()}
          </span>
          <span className="flex items-center gap-1.5">
            <MapPin className="h-4 w-4 text-slate-400" />
            {event.venue}
          </span>
        </div>
      </div>

      <ErrorAlert message={error} />

      {booking && payment ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <h2 className="text-lg font-bold text-slate-900">
            Booking Summary: {booking.booking_reference}
          </h2>
          <div className="divide-y divide-slate-100 text-sm">
            {booking.items.map((line) => (
              <div key={line.id} className="flex justify-between py-2">
                <span>
                  {line.ticket_type_name} x {line.quantity} (@ {line.unit_price})
                </span>
                <span className="font-medium">{line.subtotal}</span>
              </div>
            ))}
          </div>
          <div className="flex justify-between border-t border-slate-200 pt-3 text-base font-bold">
            <span>Server-Computed Total</span>
            <span>{booking.total_amount}</span>
          </div>

          {payment.status === "pending" && (
            <div className="rounded-lg bg-slate-50 p-4 space-y-3">
              <p className="text-sm font-medium text-slate-700">
                Simulated Payment ({payment.transaction_ref}) — Choose outcome:
              </p>
              <div className="flex gap-3">
                <Button
                  loading={submitting}
                  onClick={() => void handleSimulatePayment("success")}
                >
                  Simulate Payment Success
                </Button>
                <Button
                  variant="danger"
                  loading={submitting}
                  onClick={() => void handleSimulatePayment("failed")}
                >
                  Simulate Payment Failure
                </Button>
              </div>
            </div>
          )}

          {payment.status === "success" && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 flex items-center justify-between">
              <div className="flex items-center gap-2 text-emerald-800">
                <CheckCircle2 className="h-5 w-5" />
                <span className="font-medium">
                  Payment confirmed! {booking.tickets.length} ticket(s) issued.
                </span>
              </div>
              <Link to="/my-tickets">
                <Button size="sm">View My Tickets</Button>
              </Link>
            </div>
          )}

          {payment.status === "failed" && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4 flex items-center justify-between">
              <div className="flex items-center gap-2 text-red-800">
                <XCircle className="h-5 w-5" />
                <span className="font-medium">Payment failed. Reserved inventory has been released.</span>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setBooking(null);
                  setPayment(null);
                }}
              >
                Try Again
              </Button>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <h2 className="text-lg font-bold text-slate-900">Select Tickets</h2>
          {event.ticket_types.length === 0 ? (
            <p className="text-sm text-slate-500">No ticket types configured yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {event.ticket_types.map((tt) => (
                <div key={tt.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <h3 className="font-semibold text-slate-900">{tt.name}</h3>
                    <p className="text-sm text-slate-500">{tt.description}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      Price: <span className="font-semibold text-slate-800">{tt.price}</span> | Remaining:{" "}
                      <span className="font-semibold text-slate-800">{tt.remaining}</span> | Max/order:{" "}
                      {tt.max_per_purchase}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <input
                      type="number"
                      min={0}
                      max={Math.min(tt.remaining, tt.max_per_purchase)}
                      disabled={!user || user.role !== "attendee" || tt.remaining === 0}
                      value={quantities[tt.id] ?? 0}
                      onChange={(e) => handleQtyChange(tt.id, Number(e.target.value))}
                      aria-label={`Quantity for ${tt.name}`}
                      className="w-20 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                  </div>
                </div>
              ))}
            </div>
          )}

          {user?.role === "attendee" ? (
            <div className="pt-2">
              <Button loading={submitting} onClick={() => void handleCreateBooking()}>
                Reserve & Proceed to Payment
              </Button>
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              {user
                ? "Only attendee accounts can book online."
                : "Please login as an attendee to book tickets."}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
