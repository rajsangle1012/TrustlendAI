import { Desk, Assessment, Journal, Back } from "../components/Workbench";
import LiveCapture, { Geo } from "../components/LiveCapture";
import Evidence from "../components/Evidence";
import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  User,
  Building2,
  FileText,
  Landmark,
  Camera,
  CheckCircle,
  ArrowRight,
  Plus,
} from "lucide-react";
import { api, upload, coverage, checks, money } from "../api";
const borrowerSteps = [
  "Personal & Business Details",
  "Identity KYC",
  "Business KYC",
  "Bank Aggregation",
  "Video Selfie & Geotag",
  "Profile Completed",
];

const stepIcons = [User, FileText, Building2, Landmark, Camera, CheckCircle];

function Progress({ step }) {
  return (
    <div className="tl-progress">
      {borrowerSteps.map((name, i) => (
        <div
          className={`tl-progress-step ${i <= step ? "active" : ""}`}
          key={name}
        >
          <span>{i + 1}</span>
          <small>{name}</small>
        </div>
      ))}
    </div>
  );
}

function Field({
  label,
  name,
  value,
  onChange,
  type = "text",
  required = true,
  ...props
}) {
  return (
    <label className="tl-field">
      {label}
      {required && " *"}
      <input
        name={name}
        type={type}
        value={value || ""}
        onChange={onChange}
        required={required}
        {...props}
      />
    </label>
  );
}

function SelectField({ label, name, value, onChange, options }) {
  return (
    <label className="tl-field">
      {label} *
      <select name={name} value={value || ""} onChange={onChange} required>
        <option value="">Select {label.toLowerCase()}</option>
        {options.map((item) => (
          <option key={item}>{item}</option>
        ))}
      </select>
    </label>
  );
}
function Picker({
  label,
  accept = "application/pdf,image/png,image/jpeg",
  file,
  onFile,
}) {
  const [busy, set] = useState(false),
    [error, err] = useState("");
  async function select(f) {
    if (!f) return;
    set(true);
    err("");
    try {
      if (f.size > 16777216 || !accept.includes(f.type) || !f.type)
        throw Error("Check format and 16 MB limit");
      onFile(await upload(f));
    } catch (e) {
      err(e.message);
    } finally {
      set(false);
    }
  }
  return (
    <div className="upload">
      <label>
        {label}
        <input
          type="file"
          accept={accept}
          disabled={busy}
          onChange={(e) => select(e.target.files[0])}
        />
      </label>
      {busy && <small>Uploading…</small>}
      {file && (
        <a target="_blank" rel="noreferrer" href={"/api/file/" + file.id}>
          View {file.name}
        </a>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
function LiveScore({profile,full=false}) {
  const [result, setResult] = useState(null);
  const [retry,again] = useState(0);
  const data=JSON.stringify(profile);
  useEffect(()=>{
    if(!Object.keys(JSON.parse(data).files||{}).length)return;
    let active=true;
    const timer=setTimeout(()=>{
      api("score",JSON.parse(data)).then(value=>{
        if(active) setResult({data,value})
      }).catch(e=>{if(active)setResult({data,error:e.message})})
    },350)
    return ()=>{active=false; clearTimeout(timer)}
  },[data,retry]);
  if(!Object.keys(profile.files||{}).length) return null;
  if(result?.data!==data)return <p role="status">Reading evidence and updating scores…</p>;
  if(result.error)return <p role="alert">{result.error} <button type="button" onClick={()=>{setResult(null);again(n=>n+1)}}>Retry scoring</button></p>;
  const a=result.value;
  if(full)return <Assessment loan={{assessment:a}}/>;
  return <section className="assessment" aria-live="polite">
    <div className="row"><small>LIVE EVIDENCE READINESS</small><strong>{a.readiness}/100</strong></div>
    <div className="track"><i style={{width:a.readiness+"%"}}/></div>
    <p>Cash-flow risk · {a.risk==null?"Unassessed — needs three readable months with positive total credits.":a.risk+"/100"}</p>
    <details><summary>See points and outstanding checks</summary>
    {a.parts.map(([k,v,m])=><div className="row" key={k}><span>{k}</span><b>{v}/{m}</b></div>)}
    <p>{a.missing.join(" · ")}</p><p>{a.reason}</p></details>
  </section>
}

function LenderQueue({user,run}){
  const [code,enter]=useState("");
  return <>
   {user.locked?.length>0 && <main style={{paddingBottom:0}}><section>
    <h2>New private requests ({user.locked.length})</h2>
    <p>{user.locked.join(" · ")}</p>
    <p>Enter the case code from the borrower’s Applications page to view one request in this browser.</p>
    <form onSubmit={async e=>{e.preventDefault();if(await run("unlock",{code:code.trim()}))enter("")}}>
    <input aria-label="Case code" type="password" autoComplete="off" required placeholder="Case code" value={code} onChange={e=>enter(e.target.value)}/>
    <button className="primary">Open in queue</button></form>
   </section></main>}
   <Desk user={user}/>
  </>
}

export function BorrowerOnboarding({ user, run }) {
  const [form, set] = useState({
    fullName: user.name,
    email: user.email,
    files: {},
    step: 0,
    ...user.profile,
  });
  const [error, err] = useState("");
  const { step, files } = form;
  const [busy, block] = useState(false);
  const Icon = stepIcons[step];
  const patch = (v) => set((old) => ({ ...old, ...v }));
  const update = (e) => patch({ [e.target.name]: e.target.value });
  const add = (k, f) =>
    set((old) => ({ ...old, files: { ...old.files, [k]: f } }));
  const pick = (name, label, accept) => (
    <Picker
      key={name}
      label={label}
      accept={accept}
      file={files[name]}
      onFile={(f) => add(name, f)}
    />
  );
  function move(n) {
    err("");
    patch({ step: n });
    window.scrollTo(0, 0);
  }
  async function save(next) {
    const ok = await run(
      "profile",
      { ...form, step: next, completed: next === 5 },
      next === 5 ? "/borrower-dashboard" : null,
      "PUT",
    );
    if (ok && next < 5) move(next);
  }
  function submit(e) {
    e.preventDefault();
    if (step === 1 && !(files.panFile && files.aadhaarFile))
      return err("Select both sample identity documents.");
    if (
      step === 2 &&
      !(files.gstFile || files.udyamFile || files.registrationFile)
    )
      return err("Select one business document.");
    if (busy || step === 5) return;
    save(step + 1);
  }
  return (
    <main>
      <small>BORROWER &nbsp; / &nbsp; SAMPLE DATA ONLY</small>
      <h1>Business profile</h1>
      <Progress step={step} />
      <LiveScore profile={form} />
      <form className="tl-card" onSubmit={submit}>
        <h2>
          <Icon />
          {borrowerSteps[step]}
        </h2>
        <p>
          Step {step + 1} of 6 · Use fictional samples only. Never select
          original Aadhaar, PAN or banking files. Files upload immediately to
          the local demo.
        </p>
        {step === 0 && !form.businessName && (
          <button
            type="button"
            onClick={() =>
              patch({
                fullName: "Asha Shah",
                phone: "0000000001",
                businessName: "Sample Tools",
                businessType: "Proprietorship",
                businessAddress: "Mumbai",
                businessAge: "4",
                turnover: "₹10–25 lakh",
                panLast4: "111A",
                aadhaarLast4: "1234",
                accountHolder: "Asha Shah",
                accountLast4: "1234",
                bank: user.banks[0],
                accountType: "Current",
                declaredCredits: "83000",
              })
            }
          >
            Fill sample details for the included PDFs
          </button>
        )}
        {step === 1 && (
          <p>
            For the sample, choose Identity.jpg and Aadhaar.pdf in the samples
            folder.
          </p>
        )}
        {step === 2 && (
          <p>
            One registration file is enough. For the sample, use
            Registration.pdf.
          </p>
        )}
        {step === 0 && (
          <div className="tl-grid">
            <Field
              label="Full name"
              name="fullName"
              value={form.fullName}
              onChange={update}
            />
            <Field
              label="Email"
              name="email"
              type="email"
              value={form.email}
              onChange={update}
            />
            <Field
              label="Mobile number"
              name="phone"
              type="tel"
              pattern="[0-9]{10}"
              maxLength="10"
              value={form.phone}
              onChange={update}
            />
            <Field
              label="Business name"
              name="businessName"
              value={form.businessName}
              onChange={update}
            />
            <SelectField
              label="Business type"
              name="businessType"
              value={form.businessType}
              onChange={update}
              options={[
                "Proprietorship",
                "Partnership",
                "Private Limited",
                "LLP",
                "Other",
              ]}
            />
            <Field
              label="Business address"
              name="businessAddress"
              value={form.businessAddress}
              onChange={update}
            />
            <Field
              label="Years in operation"
              name="businessAge"
              type="number"
              min="0"
              value={form.businessAge}
              onChange={update}
            />
            <SelectField
              label="Annual turnover"
              name="turnover"
              value={form.turnover}
              onChange={update}
              options={[
                "Below ₹10 lakh",
                "₹10–25 lakh",
                "₹25–50 lakh",
                "₹50 lakh–1 crore",
                "₹1–5 crore",
                "Above ₹5 crore",
              ]}
            />
          </div>
        )}
        {step === 1 && (
          <div className="tl-grid">
            <Field
              label="Demo PAN ending"
              name="panLast4"
              pattern="[A-Za-z0-9]{4}"
              maxLength={4}
              placeholder="Last 4 characters"
              value={form.panLast4}
              onChange={update}
            />
            <Field
              label="Demo Aadhaar ending"
              name="aadhaarLast4"
              pattern="[0-9]{4}"
              maxLength={4}
              placeholder="Last 4 digits"
              value={form.aadhaarLast4}
              onChange={update}
            />
            {pick("panFile", "Sample PAN • required")}
            {pick("aadhaarFile", "Sample masked Aadhaar • required")}
            <p>
              DigiLocker is planned. Local OCR runs during evidence analysis. It
              cannot authenticate identity.
            </p>
          </div>
        )}
        {step === 2 && (
          <>
            <p>
              Add at least one sample business document. EntityLocker is
              planned.
            </p>
            <div className="tl-grid">
              <Field
                label="GSTIN"
                name="gstin"
                value={form.gstin}
                onChange={update}
                required={false}
                maxLength={15}
              />
              <Field
                label="Udyam registration number"
                name="udyam"
                value={form.udyam}
                onChange={update}
                required={false}
              />
              <Field
                label="Business registration number"
                name="registrationNumber"
                value={form.registrationNumber}
                onChange={update}
                required={false}
              />
              {pick("gstFile", "GST certificate")}
              {pick("udyamFile", "Udyam certificate")}
              {pick("registrationFile", "Registration proof")}
            </div>
          </>
        )}
        {step === 3 && (
          <>
            <p>
              Account Aggregator simulation · No bank access. Use fictional
              details.
            </p>
            <div className="tl-grid">
              <SelectField
                label="Bank"
                name="bank"
                value={form.bank}
                options={user.banks}
                onChange={update}
              />
              <SelectField
                label="Account type"
                name="accountType"
                value={form.accountType}
                options={["Current", "Savings"]}
                onChange={update}
              />
              <Field
                label="Account holder"
                name="accountHolder"
                value={form.accountHolder}
                onChange={update}
              />
              <Field
                label="Account ending"
                name="accountLast4"
                pattern="[0-9]{4}"
                maxLength={4}
                value={form.accountLast4}
                onChange={update}
              />
              <Field
                label="Average monthly credits for statement period (₹)"
                name="declaredCredits"
                value={form.declaredCredits}
                onChange={update}
                type="number"
                min="0"
                max="999999999999"
                step="0.01"
                required={false}
              />
              {pick(
                "statement",
                "Statement • supported format in Statement.pdf",
                "application/pdf,image/jpeg,image/png",
              )}
            </div>
            <label className="tick">
              <input
                type="checkbox"
                required
                checked={!!form.consent}
                onChange={(e) => patch({ consent: e.target.checked })}
              />
              Use sample bank information in this demo.
            </label>
          </>
        )}
        {step === 4 && <LiveCapture files={files} add={add} block={block} />}
        {step === 5 && <Summary p={form} />}
        {error && <p role="alert">{error}</p>}
        <div className="row">
          <button
            type="button"
            disabled={busy}
            onClick={() => (step ? move(step - 1) : save(0))}
          >
            {step ? "Back" : "Save draft"}
          </button>
          {step === 5 ? (
            <Link className="primary" to="/borrower-dashboard">
              Open dashboard
            </Link>
          ) : (
            <button className="primary" disabled={busy}>
              Save and continue <ArrowRight size={16} />
            </button>
          )}
        </div>
      </form>
    </main>
  );
}
export function LenderOnboarding({ user, run }) {
  const [form, set] = useState({
    fullName: user.name,
    email: user.email,
    ...user.profile,
  });
  const update = (e) => set({ ...form, [e.target.name]: e.target.value });
  function submit(e) {
    e.preventDefault();
    run("profile", form, "/lender-dashboard", "PUT");
  }
  return (
    <main className="tl-page">
      <div className="tl-container">
        <div className="tl-heading">
          <span className="tl-eyebrow">LENDER PORTAL</span>
          <h1>Institution onboarding</h1>
          <p>
            Sandbox only. Your institution is fixed after saving. No employee
            verification.
          </p>
        </div>
        <form className="tl-card" onSubmit={submit}>
          <div className="tl-grid">
            <SelectField
              label="Institution"
              name="bankName"
              value={form.bankName}
              onChange={update}
              options={user.bank ? [user.bank] : user.banks}
            />
            <Field
              label="Employee ID"
              name="employeeId"
              value={form.employeeId}
              onChange={update}
            />
            <Field
              label="Full name"
              name="fullName"
              value={form.fullName}
              onChange={update}
            />
            <Field
              label="Official email"
              name="email"
              type="email"
              value={form.email}
              onChange={update}
            />
            <Field
              label="Mobile number"
              name="phone"
              type="tel"
              pattern="[0-9]{10}"
              maxLength="10"
              value={form.phone}
              onChange={update}
            />
            <Field
              label="Designation"
              name="designation"
              value={form.designation}
              onChange={update}
            />
            <SelectField
              label="Department"
              name="department"
              value={form.department}
              onChange={update}
              options={[
                "Credit",
                "MSME Lending",
                "Risk Management",
                "Loan Operations",
                "Branch Banking",
              ]}
            />
            <Field
              label="Branch name"
              name="branchName"
              value={form.branchName}
              onChange={update}
            />
            <Field
              label="Branch address"
              name="branchAddress"
              value={form.branchAddress}
              onChange={update}
            />
          </div>
          <div className="tl-actions">
            <button
              type="button"
              className="tl-secondary"
              onClick={() => history.back()}
            >
              Back
            </button>
            <button className="tl-primary">Save lender profile</button>
          </div>
        </form>
      </div>
    </main>
  );
}
function Summary({ p }) {
  return (
    <>
      <div className="banner">
        <strong>{coverage(p)}% of requested uploads and details supplied</strong>
        <p>Includes optional items. Document authenticity is unverified.</p>
        <progress value={coverage(p)} max="100" />
      </div>
      <div className="tl-grid">
        {checks(p).map(([k, v]) => (
          <div key={k}>
            {k} · <b>{v ? "Provided" : "Missing"}</b>
          </div>
        ))}
      </div>
      <h3>Business & identity</h3>
      <p>
        {p.fullName} · {p.email} · {p.phone}
      </p>
      <p>
        {p.businessName} · {p.businessType} · {p.businessAge} years ·{" "}
        {p.businessAddress}
      </p>
      <p>
        PAN ••••{p.panLast4} &nbsp; Aadhaar ••••{p.aadhaarLast4}
      </p>
      <p>
        GSTIN {p.gstin || "—"} · Udyam {p.udyam || "—"} · Registration{" "}
        {p.registrationNumber || "—"}
      </p>
      <h3>Financial information</h3>
      <p>
        Declared turnover {p.turnover} · {p.bank} · {p.accountType} ••••
        {p.accountLast4} · {p.accountHolder} (simulation)
      </p>
      <h3>Source files</h3>
      <p>{p.location || "Location not shared"}</p>
      {Object.entries(p.files).map(([k, f]) => (
        <div className="line" key={k}>
          <b>{k.replace(/([A-Z])/g, " $1")}</b>
          <Geo value={f.capture} />
          <a href={"/api/file/" + f.id} target="_blank" rel="noreferrer">
            {f.name} ↗
          </a>
        </div>
      ))}
    </>
  );
}
export function NewApplication({ user, run }) {
  const [form, set] = useState({ lenders: [] }),
    [review, toggle] = useState(false);
  const update = (e) => set({ ...form, [e.target.name]: e.target.value });
  const p = user.profile;
  return (
    <main>
      <small>FUNDING REQUEST</small>
      <h1>{review ? "Review your request" : "New application"}</h1>
      {review ? (
        <section>
          <h2>
            {money(form.amount)} · {form.purpose}
          </h2>
          <p>
            {form.months} months · {form.rate}% preferred annual interest
          </p>
          <p>
            Send this profile and all attached evidence to{" "}
            {form.lenders.join(", ")}. Each institution reviews separately.
          </p>
          {user.hosted && <p>Use fictional evidence only. Sign in as the selected lender in this browser after submitting. In another browser, use the case code under Applications. Anyone with that code and the assigned demo login can review the files.</p>}
          <Summary p={p} />
          <div className="row">
            <button onClick={() => toggle(false)}>Edit</button>
            <button
              className="primary"
              onClick={() => run("loans", form, "/application-tracking")}
            >
              Submit application
            </button>
          </div>
        </section>
      ) : (
        <form
          className="tl-card"
          onSubmit={(e) => {
            e.preventDefault();
            toggle(true);
            window.scrollTo(0, 0);
          }}
        >
          <div className="tl-grid">
            <Field
              label="Amount (₹)"
              type="number"
              min="1"
              max="1000000000"
              name="amount"
              value={form.amount}
              onChange={update}
            />
            <Field
              label="Preferred annual rate (%)"
              type="number"
              min=".01"
              max="100"
              step=".01"
              name="rate"
              value={form.rate}
              onChange={update}
            />
            <SelectField
              label="Purpose"
              name="purpose"
              options={[
                "Working capital",
                "Equipment",
                "Expansion",
                "Inventory",
                "Other",
              ]}
              value={form.purpose}
              onChange={update}
            />
            <SelectField
              label="Term in months"
              name="months"
              options={[6, 12, 24, 36, 48, 60]}
              value={form.months}
              onChange={update}
            />
          </div>
          {Number(form.amount) > 0 &&
            Number(form.months) > 0 &&
            Number(form.rate) > 0 && (
              <div className="estimate">
                Estimated monthly payment{" "}
                <b>
                  {money(
                    Math.round(
                      (form.amount * (form.rate / 1200)) /
                        (1 - (1 + form.rate / 1200) ** -form.months),
                    ),
                  )}
                </b>{" "}
                · excludes fees
              </div>
            )}
          <h3>Select lenders</h3>
          <p>Illustrative annual rates only. No offers are being issued.</p>
          {user.banks.map((b, i) => (
            <label className="tick" key={b}>
              <input
                type="checkbox"
                checked={form.lenders.includes(b)}
                onChange={(e) =>
                  set({
                    ...form,
                    lenders: e.target.checked
                      ? [...form.lenders, b]
                      : form.lenders.filter((x) => x !== b),
                  })
                }
              />
              {b} · {10 + i}–{14 + i}%
            </label>
          ))}
          <button disabled={!form.lenders.length} className="primary">
            Review request
          </button>
        </form>
      )}
    </main>
  );
}
const closed = (a) => ["Approved", "Rejected"].includes(a.status);
const returned = (a) =>
  ["Request documents", "Return for correction"].includes(a.status);
export function Dashboard({ user, tracking, updates, run }) {
  const [q, search] = useState(""),
    [status, filter] = useState("");
  const { loans, role, profile: p } = user,
    l = role === "lender";
  if (l && !updates) return <LenderQueue user={user} run={run} />;
  const list = loans.filter(
    (a) =>
      (!status || a.status === status) &&
      [a.id, a.bank, a.snapshot.businessName, a.snapshot.fullName]
        .join(" ")
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  const link = (a) => (l ? "/lender-review/" : "/application/") + a.id;
  return (
    <main>
      <small>
        {l ? "LENDER" : "BORROWER"} WORKSPACE &nbsp; / &nbsp; LOCAL DEMO
      </small>
      <div className="row">
        <h1>
          {updates
            ? "Recent activity"
            : tracking
              ? "Your applications"
              : l
                ? user.bank || "Credit workspace"
                : "Hello, " + user.name.split(" ")[0]}
        </h1>
        {!p.completed ? (
          <Link className="primary" to={"/" + role + "-onboarding"}>
            Continue profile
          </Link>
        ) : (
          !l && (
            <Link className="primary" to="/new-application">
              <Plus size={17} />
              New application
            </Link>
          )
        )}
      </div>
      {updates ? (
        <section>
          {!loans.length && <p>No activity yet.</p>}
          {loans
            .flatMap((a) => a.history.map((h) => ({ ...h, a })))
            .sort((a, b) => b.at.localeCompare(a.at))
            .map(({ a, at, status, note }) => (
              <Link className="line" key={a.id + at} to={link(a)}>
                <div>
                  <b>
                    {a.bank} · {status}
                  </b>
                  <p>
                    {a.id} · {note}
                  </p>
                </div>
                {new Date(at).toLocaleString()}
              </Link>
            ))}
        </section>
      ) : (
        <>
          {!tracking && (
            <>
              <div className="stats">
                {[
                  ["Lender requests", loans.length],
                  [
                    "Awaiting review",
                    loans.filter((a) => !closed(a) && !returned(a)).length,
                  ],
                  ["Borrower action", loans.filter(returned).length],
                  [
                    "Approved",
                    loans.filter((a) => a.status === "Approved").length,
                  ],
                ].map(([k, v]) => (
                  <section key={k}>
                    {k}
                    <h2>{v}</h2>
                  </section>
                ))}
              </div>
              {!l && (
                <div className="banner">
                  <div className="row">
                    <b>
                      {p.businessName || "Set up your business"} ·{" "}
                      {p.completed ? "Profile complete" : "In progress"}
                    </b>
                    <Link to="/borrower-onboarding">View profile ↗</Link>
                  </div>
                  <progress max="100" value={coverage(p)} />
                  <p>
                    {coverage(p)}% of requested uploads and details supplied ·{" "}
                    {checks(p)
                      .filter((x) => !x[1])
                      .map((x) => x[0])
                      .join(", ") || "Field checks are scored separately"}{" "}
                    {coverage(p) < 100 ? "outstanding" : ""}
                  </p>
                </div>
              )}
            </>
          )}
          {!l && p.completed && !tracking && (
            <><LiveScore profile={p} full/><Evidence key={JSON.stringify(p.files)} scope="profile" /></>
          )}
          <section>
            <h2>{l ? "Application queue" : "Funding requests"}</h2>
            <div className="tl-grid">
              <input
                aria-label="Search"
                placeholder="Search name, bank or ID"
                value={q}
                onChange={(e) => search(e.target.value)}
              />
              <select
                aria-label="Status"
                value={status}
                onChange={(e) => filter(e.target.value)}
              >
                <option value="">All statuses</option>
                {["Submitted", "Resubmitted", ...user.actions].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </div>
            {!list.length && (
              <p>
                {loans.length
                  ? "No matching requests."
                  : "No applications yet. Submitted requests will appear here."}
              </p>
            )}
            {list.map((a) => (
              <div key={a.id}>
              <Link className="line" to={link(a)}>
                <div>
                  <b>{l ? a.snapshot.businessName : a.bank}</b>
                  <p>
                    {a.id} · {a.purpose} · Readiness {a.assessment.readiness}/100 · Cash risk {a.assessment.risk==null?"Unassessed":a.assessment.risk+"/100"}
                  </p>
                </div>
                <strong>{money(a.amount)}</strong>
                <span className="badge">{a.status} ↗</span>
              </Link>
              {a.reviewCode && <details><summary>Private case code · {a.id}</summary>
              <p>Only share with the intended reviewer. In another browser, sign in as {a.bank} and enter this code.</p>
              <code>{a.reviewCode}</code></details>}
              </div>
            ))}
          </section>
        </>
      )}
    </main>
  );
}
export function Review({ loan: a, user, run }) {
  const [file, set] = useState();
  const [decision, decide] = useState("");
  const [tab, choose] = useState("Overview");
  useEffect(()=>{
    choose("Overview");
    function openSource(e){if(e.detail.scope===a?.id)choose("Evidence")}
    window.addEventListener("source",openSource);
    return ()=>window.removeEventListener("source",openSource);
  },[a?.id]);
  if (!a) return <main>Request unavailable.</main>;
  const l = user.role === "lender";
  return (
    <main>
      <Back lender={l} />
      <small>
        {a.id} / {a.bank}
      </small>
      <div className="row">
        <h1>{a.snapshot.businessName}</h1>
        <span className="badge">{a.status}</span>
      </div>
      <div className="caseGrid">
        <div>
          {l && <div className="caseNav">{["Overview","Evidence","History","Staff notes"].map(k=>
            <button key={k} type="button" aria-pressed={tab===k} onClick={()=>choose(k)}>{k}{k==="Staff notes" && a.flags?.length>0?" ("+a.flags.length+")":""}</button>)}</div>}
          <div hidden={l && tab!=="Overview"}>
          <Assessment loan={a} />
          <section>
            <h2>
              {money(a.amount)} · {a.purpose}
            </h2>
            <p>
              {a.months} months · {a.rate}% requested annual interest
            </p>
            <p>
              {a.snapshot.fullName} · {a.snapshot.businessType} ·{" "}
              {a.snapshot.businessAddress}
            </p>
            <details>
              <summary>
                Submitted profile & evidence ·{" "}
                {Object.keys(a.snapshot.files).length} files
              </summary>
              <Summary p={a.snapshot} />
            </details>
          </section>
          {l && <button className="inspectCase" onClick={()=>choose("Evidence")}>Check extracted fields and originals →</button>}
          </div>
          <div hidden={l && tab!=="Evidence"}><Evidence key={a.history.length} scope={a.id} /></div>
          <div hidden={l && tab!=="History"}>
          <section>
            <h2>Review history</h2>
            {a.history.map((h) => (
              <div className="line" key={h.at}>
                <div>
                  <b>{h.status}</b>
                  <p>{h.note}</p>
                </div>
                {new Date(h.at).toLocaleString()}
              </div>
            ))}
          </section>
          </div>
          {l && <div hidden={tab!=="Staff notes"}><Journal loan={a} run={run} /></div>}
        </div>
        <div className="caseRail">
          {!closed(a) && (l || returned(a)) && (
            <form
              className="tl-card"
              onSubmit={(e) => {
                e.preventDefault();
                if (
                  l &&
                  ["Approved", "Rejected"].includes(decision) &&
                  !window.confirm(
                    "Record " +
                      decision +
                      " for " +
                      a.id +
                      "? This closes the request.",
                  )
                )
                  return;
                run(
                  "loans/" + a.id,
                  {
                    status: "Resubmitted",
                    ...Object.fromEntries(new FormData(e.target)),
                    version: a.history.length,
                    attachment: file?.id,
                  },
                  null,
                );
              }}
            >
              <h2>{l ? "Record decision" : "Respond to the lender"}</h2>
              {l ? (
                <label>
                  Next action
                  <select
                    required
                    name="status"
                    value={decision}
                    onChange={(e) => decide(e.target.value)}
                  >
                    <option value="">Choose an action</option>
                    {user.actions.map((x) => (
                      <option
                        disabled={x === "Approved" && !!a.flags?.length}
                        key={x}
                      >
                        {x}
                      </option>
                    ))}
                  </select>
                </label>
              ) : (
                <Picker
                  label="Additional document (optional)"
                  file={file}
                  onFile={set}
                />
              )}
              <label>
                {l ? "Remarks visible to borrower" : "Reply to lender"}
                <textarea required maxLength={1600} rows="3" name="note" />
              </label>
              {l && a.flags?.length > 0 && (
                <p role="alert">
                  Resolve all open staff flags before approval.
                </p>
              )}
              <button className="primary">
                {l ? "Save decision" : "Resubmit"}
              </button>
            </form>
          )}
        </div>
      </div>
    </main>
  );
}
