import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, MapPin, Search } from "lucide-react";
import { extractApiError } from "../api/client";
import { eventsApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Input } from "../components/Input";
import { Pagination } from "../components/Pagination";
import { Spinner } from "../components/Spinner";
import type { EventItem } from "../types/api";

export function EventsPage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadEvents = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await eventsApi.list({
        search: search || undefined,
        category: category || undefined,
        date_from: dateFrom ? new Date(dateFrom).toISOString() : undefined,
        date_to: dateTo ? new Date(dateTo).toISOString() : undefined,
        page,
      });
      setEvents(data.results);
      setCount(data.count);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setLoading(false);
    }
  }, [search, category, dateFrom, dateTo, page]);

  useEffect(() => {
    void loadEvents();
  }, [loadEvents]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Upcoming Events</h1>
          <p className="text-sm text-slate-500">Browse published events and book your tickets</p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-5">
        <div className="lg:col-span-2 relative">
          <Input
            placeholder="Search by title, venue, category..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
        </div>
        <Input
          placeholder="Category (e.g. Music, Tech)"
          value={category}
          onChange={(e) => {
            setPage(1);
            setCategory(e.target.value);
          }}
        />
        <Input
          type="date"
          aria-label="Date from"
          value={dateFrom}
          onChange={(e) => {
            setPage(1);
            setDateFrom(e.target.value);
          }}
        />
        <div className="flex gap-2">
          <Input
            type="date"
            aria-label="Date to"
            value={dateTo}
            onChange={(e) => {
              setPage(1);
              setDateTo(e.target.value);
            }}
          />
          <Button variant="secondary" onClick={() => void loadEvents()} aria-label="Filter">
            <Search className="h-4 w-4" />
          </Button>
        </div>
      </div>

      <ErrorAlert message={error} />

      {loading ? (
        <Spinner label="Loading events..." />
      ) : events.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-slate-500">
          No published events match your filters.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {events.map((ev) => (
            <div
              key={ev.id}
              className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm hover:shadow-md transition-shadow"
            >
              <div>
                <span className="inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                  {ev.category}
                </span>
                <h2 className="mt-2 text-lg font-bold text-slate-900">{ev.title}</h2>
                <p className="mt-1 text-xs text-slate-500">by {ev.organizer_name}</p>
                <p className="mt-2 line-clamp-2 text-sm text-slate-600">{ev.description}</p>
                <div className="mt-4 space-y-1.5 text-xs text-slate-600">
                  <div className="flex items-center gap-1.5">
                    <Calendar className="h-4 w-4 text-slate-400" />
                    <span>{new Date(ev.start_time).toLocaleString()}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <MapPin className="h-4 w-4 text-slate-400" />
                    <span>{ev.venue}</span>
                  </div>
                </div>
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3">
                <span className="text-xs font-medium text-slate-500">
                  {ev.ticket_types.length} ticket tier(s)
                </span>
                <Link to={`/events/${ev.id}`}>
                  <Button size="sm">View & Book</Button>
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}

      <Pagination page={page} totalCount={count} onPageChange={setPage} />
    </div>
  );
}
