import { useState, type FormEvent } from "react";
import { Navigate, Link, useNavigate } from "react-router-dom";
import { Building2, Loader2 } from "lucide-react";
import { AxiosError } from "axios";
import { useAuth } from "../lib/auth";

export default function SignupPage() {
  const { user, signup } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", gstin: "", pan: "", city: "", state: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const { email, password, ...org } = form;
      await signup(email.trim(), password, org);
      navigate("/", { replace: true });
    } catch (err) {
      const detail = (err as AxiosError<{ detail?: string }>).response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Could not create the organization. Try again.");
    } finally {
      setBusy(false);
    }
  };

  const input = "w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface text-ink focus:outline-none focus:ring-2 focus:ring-primary";

  return (
    <div className="min-h-screen flex items-center justify-center bg-page py-10">
      <div className="w-full max-w-lg bg-surface border border-line rounded-2xl shadow-modal p-8">
        <div className="flex flex-col items-center mb-6">
          <div className="w-12 h-12 rounded-xl bg-primary flex items-center justify-center mb-3">
            <Building2 className="text-white" size={26} />
          </div>
          <h1 className="text-xl font-bold text-ink">Create your organization</h1>
          <p className="text-sm text-muted">You'll be its Super Admin — set up teams next.</p>
        </div>

        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-muted mb-1">Organization name *</label>
            <input required value={form.name} onChange={set("name")} className={input} placeholder="Acme Labs Pvt Ltd" />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-muted mb-1">GSTIN</label>
              <input value={form.gstin} onChange={set("gstin")} className={`${input} tnum`} placeholder="29ABCDE1234F1Z5" />
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">PAN</label>
              <input value={form.pan} onChange={set("pan")} className={`${input} tnum`} placeholder="ABCDE1234F" />
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">City</label>
              <input value={form.city} onChange={set("city")} className={input} placeholder="Bengaluru" />
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">State</label>
              <input value={form.state} onChange={set("state")} className={input} placeholder="Karnataka" />
            </div>
          </div>
          <div className="border-t border-line pt-4 space-y-4">
            <p className="text-[13px] font-semibold text-ink">Super Admin login</p>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Work email *</label>
              <input required type="email" value={form.email} onChange={set("email")} className={input} placeholder="you@company.in" />
            </div>
            <div>
              <label className="block text-xs font-medium text-muted mb-1">Password * (min 8 chars)</label>
              <input required type="password" minLength={8} value={form.password} onChange={set("password")} className={input} placeholder="••••••••" />
            </div>
          </div>

          {error && <p className="text-sm text-danger-fg bg-danger-bg rounded-lg px-3 py-2">{error}</p>}

          <button type="submit" disabled={busy}
            className="w-full flex items-center justify-center gap-2 bg-primary hover:bg-primary-hover disabled:opacity-60 text-white font-medium py-2.5 rounded-lg text-sm transition-colors">
            {busy && <Loader2 size={16} className="animate-spin" />} Create organization
          </button>
        </form>

        <p className="text-xs text-muted text-center mt-6">
          Already have an account? <Link to="/login" className="text-primary font-medium">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
