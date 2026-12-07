import { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";
import { extractApiError } from "../api/client";
import { salesApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Pagination } from "../components/Pagination";
import { Spinner } from "../components/Spinner";
import type { TicketRecord } from "../types/api";

function TicketQrImage({ ticketId }: { ticketId: number }) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let url: string | null = null;
    let active = true;
    salesApi
      .fetchQrBlob(ticketId)
      .then((blob) => {
        if (!active) return;
        url = URL.createObjectURL(blob);
        setSrc(url);
      })
      .catch(() => {
        if (active) setSrc(null);
      });
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [ticketId]);

  if (!src) {
    return <div className="h-32 w-32 rounded bg-slate-100 flex items-center justify-center text-xs text-slate-400">QR</div>;
  }
  return <img src={src} alt={`QR for ticket ${ticketId}`} className="h-32 w-32 rounded border border-slate-200" />;
}

export function MyTicketsPage() {
  const [tickets, setTickets] = useState<TicketRecord[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTickets = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await salesApi.listTickets(page);
      setTickets(data.results);
      setCount(data.count);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    void loadTickets();
  }, [loadTickets]);

  const handleDownload = async (ticket: TicketRecord) => {
    try {
      const blob = await salesApi.downloadTicketBlob(ticket.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${ticket.ticket_number}.png`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(extractApiError(err));
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">My Tickets</h1>
      <ErrorAlert message={error} />
      {loading ? (
        <Spinner label="Loading tickets..." />
      ) : tickets.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-slate-500">
          You have no issued tickets yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {tickets.map((t) => (
            <div key={t.id} className="flex gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <TicketQrImage ticketId={t.id} />
              <div className="flex-1 space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-indigo-600">{t.ticket_number}</span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold uppercase text-slate-700">
                    {t.status}
                  </span>
                </div>
                <h2 className="font-bold text-slate-900">{t.event_title}</h2>
                <p className="text-sm text-slate-600">{t.ticket_type_name}</p>
                <p className="text-xs text-slate-500">{t.event_venue}</p>
                <p className="text-xs text-slate-500">{new Date(t.event_start_time).toLocaleString()}</p>
                <div className="pt-2">
                  <Button size="sm" variant="secondary" onClick={() => void handleDownload(t)}>
                    <Download className="mr-1.5 h-3.5 w-3.5" />
                    Download QR
                  </Button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      <Pagination page={page} totalCount={count} onPageChange={setPage} />
    </div>
  );
}
