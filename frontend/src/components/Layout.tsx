import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { Ticket } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { Button } from "./Button";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white sticky top-0 z-30">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-2 text-lg font-bold text-indigo-600">
              <Ticket className="h-6 w-6" />
              <span>TicketHub</span>
            </Link>
            <nav className="hidden md:flex items-center gap-4 text-sm font-medium text-slate-600">
              <Link to="/" className="hover:text-indigo-600">
                Events
              </Link>
              {user?.role === "attendee" && (
                <>
                  <Link to="/my-bookings" className="hover:text-indigo-600">
                    My Bookings
                  </Link>
                  <Link to="/my-tickets" className="hover:text-indigo-600">
                    My Tickets
                  </Link>
                </>
              )}
              {user?.role === "organizer" && (
                <>
                  <Link to="/organizer" className="hover:text-indigo-600">
                    Organizer Portal
                  </Link>
                </>
              )}
              {user?.role === "pos" && (
                <Link to="/pos" className="hover:text-indigo-600">
                  POS Terminal
                </Link>
              )}
              {user?.role === "scanner" && (
                <Link to="/scanner" className="hover:text-indigo-600">
                  Gate Scanner
                </Link>
              )}
              {user?.role === "admin" && (
                <Link to="/admin" className="hover:text-indigo-600">
                  Admin Console
                </Link>
              )}
            </nav>
          </div>
          <div className="flex items-center gap-3">
            {user ? (
              <>
                <div className="text-right hidden sm:block">
                  <p className="text-xs font-semibold text-slate-800">{user.full_name}</p>
                  <p className="text-xs text-slate-500 uppercase">{user.role}</p>
                </div>
                <Button variant="secondary" size="sm" onClick={() => void handleLogout()}>
                  Logout
                </Button>
              </>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="ghost" size="sm">
                    Login
                  </Button>
                </Link>
                <Link to="/register">
                  <Button size="sm">Sign Up</Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">{children}</main>
    </div>
  );
}
