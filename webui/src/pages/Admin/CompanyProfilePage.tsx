import { useEffect, useState } from "react";
import PageHeader from "../../components/layout/PageHeader";
import { PageBody } from "../../components/ui/Misc";
import { Card, CardHeader } from "../../components/ui/Card";
import Button from "../../components/ui/Button";
import LoadingSpinner from "../../components/common/LoadingSpinner";
import { useToast } from "../../components/ui/Toast";
import { useOrgProfile, useUpdateOrgProfile, type OrgProfile } from "../../hooks/useOrgAdmin";
import { isSuperAdmin, useAuth } from "../../lib/auth";

const FIELDS: [keyof OrgProfile, string][] = [
  ["name", "Organization name"], ["legal_name", "Legal name"], ["gstin", "GSTIN"],
  ["pan", "PAN"], ["cin", "CIN"], ["city", "City"], ["state", "State"],
  ["pincode", "Pincode"], ["address", "Registered address"],
];

export default function CompanyProfilePage() {
  const { user } = useAuth();
  const editable = isSuperAdmin(user);
  const { data, isLoading } = useOrgProfile();
  const save = useUpdateOrgProfile();
  const toast = useToast();
  const [form, setForm] = useState<Partial<OrgProfile>>({});

  useEffect(() => { if (data) setForm(data); }, [data]);
  if (isLoading || !data) return <LoadingSpinner />;

  const input = "w-full px-3 py-2 border border-line rounded-lg text-sm bg-surface text-ink disabled:opacity-70";

  return (
    <div>
      <PageHeader title="Company Profile" subtitle="Statutory identity of this organization" />
      <PageBody>
        <Card>
          <CardHeader title={data.name} />
          <div className="p-5 grid grid-cols-1 md:grid-cols-2 gap-4">
            {FIELDS.map(([k, label]) => (
              <div key={k} className={k === "address" ? "md:col-span-2" : ""}>
                <label className="block text-xs font-medium text-muted mb-1">{label}</label>
                <input
                  className={`${input} ${["gstin", "pan", "cin", "pincode"].includes(k) ? "tnum" : ""}`}
                  disabled={!editable}
                  value={(form[k] as string) ?? ""}
                  onChange={(e) => setForm({ ...form, [k]: e.target.value })}
                />
              </div>
            ))}
          </div>
          {editable && (
            <div className="px-5 pb-5 flex justify-end">
              <Button loading={save.isPending} onClick={async () => { await save.mutateAsync(form); toast("Company profile saved"); }}>
                Save changes
              </Button>
            </div>
          )}
        </Card>
      </PageBody>
    </div>
  );
}
