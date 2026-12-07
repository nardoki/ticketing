import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError } from "../api/client";
import { authApi } from "../api/endpoints";
import { Button } from "../components/Button";
import { ErrorAlert } from "../components/ErrorAlert";
import { Input } from "../components/Input";

export function RegisterPage() {
  const navigate = useNavigate();
  const [accountType, setAccountType] = useState<"attendee" | "organizer">("attendee");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [orgName, setOrgName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      if (accountType === "attendee") {
        await authApi.registerAttendee({ email, password, full_name: fullName, phone });
        setSuccessMsg("Attendee account created! Redirecting to login...");
      } else {
        await authApi.registerOrganizer({
          email,
          password,
          full_name: fullName,
          phone,
          organization_name: orgName,
          description,
        });
        setSuccessMsg(
          "Organizer application submitted! An admin must approve your account before you can create events."
        );
      }
      setTimeout(() => navigate("/login"), 1500);
    } catch (err) {
      setError(extractApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-sm mt-8">
      <h1 className="text-2xl font-bold text-slate-900">Create Account</h1>
      <div className="mt-4 grid grid-cols-2 gap-2 rounded-lg bg-slate-100 p-1">
        <button
          type="button"
          onClick={() => setAccountType("attendee")}
          className={`rounded-md py-1.5 text-sm font-medium ${
            accountType === "attendee" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600"
          }`}
        >
          Attendee
        </button>
        <button
          type="button"
          onClick={() => setAccountType("organizer")}
          className={`rounded-md py-1.5 text-sm font-medium ${
            accountType === "organizer" ? "bg-white text-indigo-600 shadow-sm" : "text-slate-600"
          }`}
        >
          Organizer
        </button>
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} className="mt-5 space-y-4">
        <ErrorAlert message={error} />
        {successMsg && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            {successMsg}
          </div>
        )}
        <Input
          label="Full Name"
          required
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />
        <Input
          label="Email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Input
          label="Phone"
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
        />
        <Input
          label="Password (min 8 chars)"
          type="password"
          minLength={8}
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {accountType === "organizer" && (
          <>
            <Input
              label="Organization Name"
              required
              value={orgName}
              onChange={(e) => setOrgName(e.target.value)}
            />
            <div className="space-y-1">
              <label className="block text-sm font-medium text-slate-700">Description</label>
              <textarea
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </>
        )}
        <Button type="submit" loading={submitting} className="w-full">
          {accountType === "attendee" ? "Register as Attendee" : "Apply as Organizer"}
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-slate-600">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-indigo-600 hover:underline">
          Login
        </Link>
      </p>
    </div>
  );
}
