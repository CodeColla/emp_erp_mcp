import { useEffect, useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import { Card, CardHeader } from "../../components/ui/Card";
import Button from "../../components/ui/Button";
import { Select } from "../../components/ui/FilterBar";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useOrgSettings, useUpdateOrgSettings, type OrgSettings } from "../../hooks/useOrgAdmin";
import { isSuperAdmin, useAuth } from "../../lib/auth";
import { MONTHS } from "../../lib/utils";
import { cn } from "../../lib/utils";

function Toggle({ on, onChange, disabled }: { on: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      disabled={disabled}
      onClick={() => onChange(!on)}
      className={cn("w-[38px] h-[22px] rounded-full p-0.5 transition-colors disabled:opacity-50",
        on ? "bg-primary" : "bg-line")}
    >
      <span className={cn("block w-[18px] h-[18px] rounded-full bg-white transition-transform",
        on && "translate-x-4")} />
    </button>
  );
}

function Row({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 py-3 border-b border-line-2 last:border-0">
      <div className="min-w-0">
        <p className="text-[13px] font-medium text-ink">{label}</p>
        {hint && <p className="text-[12px] text-muted mt-0.5">{hint}</p>}
      </div>
      <div className="flex-shrink-0">{children}</div>
    </div>
  );
}

export default function SettingsPage() {
  const { user } = useAuth();
  const editable = isSuperAdmin(user);
  const { data, isLoading } = useOrgSettings();
  const save = useUpdateOrgSettings();
  const toast = useToast();
  const [form, setForm] = useState<Partial<OrgSettings>>({});

  useEffect(() => { if (data) setForm(data); }, [data]);
  if (isLoading || !data) return <LoadingSpinner />;

  const set = <K extends keyof OrgSettings>(k: K, v: OrgSettings[K]) => setForm((f) => ({ ...f, [k]: v }));
  const num = "w-24 px-2.5 py-1.5 border border-line rounded-lg text-[13px] bg-surface text-ink tnum disabled:opacity-70";

  return (
    <div>
      <PageHeader
        title="Settings"
        subtitle="Localization, security and document policy for this organization"
        action={editable && (
          <Button loading={save.isPending} onClick={async () => { await save.mutateAsync(form); toast("Settings saved"); }}>
            Save changes
          </Button>
        )}
      />
      <PageBody className="max-w-3xl space-y-6">
        {!editable && (
          <p className="text-[12px] text-muted bg-surface-2 border border-line rounded-lg px-3 py-2">
            Only a Super Admin can change these settings.
          </p>
        )}

        <Card>
          <CardHeader title="Localization" />
          <div className="px-5 py-2">
            <Row label="Currency" hint="Used for all amounts and payroll exports">
              <Select value={form.currency ?? "INR"} onChange={(v) => set("currency", v)}
                options={[{ value: "INR", label: "₹ INR" }, { value: "USD", label: "$ USD" }]} />
            </Row>
            <Row label="Time zone" hint="Timestamps across the app and audit log">
              <Select value={form.timezone ?? "Asia/Kolkata"} onChange={(v) => set("timezone", v)}
                options={[
                  { value: "Asia/Kolkata", label: "Asia/Kolkata (IST)" },
                  { value: "Asia/Singapore", label: "Asia/Singapore" },
                  { value: "UTC", label: "UTC" },
                ]} />
            </Row>
            <Row label="Financial year starts" hint="April–March is the Indian standard">
              <Select value={String(form.fiscal_year_start_month ?? 4)}
                onChange={(v) => set("fiscal_year_start_month", Number(v))}
                options={MONTHS.slice(1).map((m, i) => ({ value: String(i + 1), label: m }))} />
            </Row>
          </div>
        </Card>

        <Card>
          <CardHeader title="Security & compliance" />
          <div className="px-5 py-2">
            <Row label="Mask sensitive identifiers by default"
                 hint="Aadhaar, PAN and bank numbers show as •••• until explicitly revealed (reveals are audit-logged)">
              <Toggle on={form.mask_pii_by_default ?? true} disabled={!editable}
                      onChange={(v) => set("mask_pii_by_default", v)} />
            </Row>
            <Row label="Require two-factor authentication" hint="Not yet enforced at login — reserved for a future release">
              <Toggle on={form.require_2fa ?? false} disabled={!editable}
                      onChange={(v) => set("require_2fa", v)} />
            </Row>
            <Row label="Audit log retention (years)" hint="Payroll records are statutorily kept for 8 years">
              <input type="number" min={1} max={25} disabled={!editable} className={num}
                value={form.audit_retention_years ?? 8}
                onChange={(e) => set("audit_retention_years", Number(e.target.value))} />
            </Row>
          </div>
        </Card>

        <Card>
          <CardHeader title="Document policy" />
          <div className="px-5 py-2">
            <Row label="Expiry alert lead time (days)" hint="How early HR is warned before a document or certification expires">
              <input type="number" min={1} max={365} disabled={!editable} className={num}
                value={form.doc_expiry_alert_days ?? 30}
                onChange={(e) => set("doc_expiry_alert_days", Number(e.target.value))} />
            </Row>
          </div>
        </Card>
      </PageBody>
    </div>
  );
}
