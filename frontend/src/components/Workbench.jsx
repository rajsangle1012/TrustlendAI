import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Flag,
  ChevronRight,
  MapPin,
  ClipboardCheck,
  FileSearch,
  ArrowUpRight,
  Wallet,
  Search,
  ArrowLeft,
  LockKeyhole,
} from "lucide-react";
import { money } from "../api";

const routes = ["Digital review", "Desk review", "Site review"];
const describe = ["Records aligned", "Clarify remotely", "Check premises"];
const icons = [ClipboardCheck, FileSearch, MapPin];
const date = (s) =>
  new Date(s).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
const closed = (a) => ["Approved", "Rejected"].includes(a.status);
function Band({ a }) {
  return (
    <span className={"pill " + a.band}>
      <i />
      {a.route}
    </span>
  );
}
export function Desk({ user }) {
  const [bucket, set] = useState("All"),
    [query, search] = useState(""),
    [status, filter] = useState(""),
    [order, sort] = useState("Newest");
  const rows = user.loans,
    active = rows.filter((a) => !closed(a));
  const total = active.reduce((s, a) => s + a.amount, 0);
  const groups = routes.map((route) =>
    active.filter((a) => a.assessment.route === route),
  );
  const list = rows.filter(
    (a) =>
      (bucket === "All" ||
        (bucket === "Flags"
          ? a.flags.length
          : bucket === "Active"
            ? !closed(a)
            : !closed(a) && a.assessment.route === bucket)) &&
      (!status || a.status === status) &&
      [
        a.id,
        a.snapshot.fullName,
        a.snapshot.businessName,
        a.snapshot.businessAddress,
        a.purpose,
      ]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase().trim()),
  );
  list.sort((a, b) =>
    order === "Highest risk"
      ? (b.assessment.risk ?? -1) - (a.assessment.risk ?? -1)
      : order === "Largest loan"
        ? b.amount - a.amount
        : (order === "Newest" ? 1 : -1) *
          b.history[0].at.localeCompare(a.history[0].at),
  );
  function change(v) {
    set(v);
    filter("");
    search("");
  }
  return (
    <main className="desk">
      <div className="row">
        <div>
          <small>
            {user.bank} &nbsp; / &nbsp; {user.name}
          </small>
          <h1>Underwriting queue</h1>
        </div>
        <div className="exposure">
          <Wallet size={19} />
          <div>
            Open requests <strong>{money(total)}</strong>
          </div>
        </div>
      </div>
      <div className="routebar">
        {groups.map((group, i) => {
          const Icon = icons[i];
          return (
            <button
              key={i}
              className={"routecell " + ["Green", "Amber", "Red"][i]}
              aria-pressed={bucket === routes[i]}
              onClick={() => change(routes[i])}
            >
              <span>
                <Icon size={18} />
                {routes[i]} <ArrowUpRight size={15} />
              </span>
              <strong>{group.length}</strong>
              {describe[i]}
              <div className="track">
                <i
                  style={{
                    width: (100 * group.length) / (active.length || 1) + "%",
                  }}
                />
              </div>
            </button>
          );
        })}
      </div>
      <div className="caption">
        Suggested review path for {active.length} open cases. Site review means
        confirming the location before scheduling a visit.
      </div>
      <section className="ledger">
        <div className="row tabs">
          {[
            ["All", rows.length],
            ["Active", active.length],
            ["Flags", rows.filter((a) => a.flags.length).length],
          ].map(([v, count]) => (
            <button
              key={v}
              onClick={() => change(v)}
              aria-pressed={bucket === v}
            >
              {v} <span>{count}</span>
            </button>
          ))}
          <span>
            {list.length} results{" "}
            {routes.includes(bucket) ? " · " + bucket : ""}
          </span>
        </div>
        <div className="tools">
          <div>
            <Search size={17} />
            <input
              placeholder="Search business, owner, city or ID"
              aria-label="Search"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </div>
          <select
            value={status}
            aria-label="Status"
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">All statuses</option>
            {["Submitted", "Resubmitted", ...user.actions].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <select
            value={order}
            aria-label="Order"
            onChange={(e) => sort(e.target.value)}
          >
            {["Newest", "Oldest", "Highest risk", "Largest loan"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        <div className="queue cols">
          <span>Business / file</span>
          <span>Amount</span>
          <span>Readiness</span>
          <span>Cash risk</span>
          <span>Suggested path</span>
          <span>Status</span>
          <span />
        </div>
        {list.map((a) => {
          const p = a.snapshot,
            v = a.assessment;
          return (
            <Link
              className="queue record"
              key={a.id}
              to={"/lender-review/" + a.id}
            >
              <span className="party">
                <span className="monogram">
                  {p.businessName
                    .split(" ")
                    .slice(0, 2)
                    .map((w) => w[0])
                    .join("")}
                </span>
                <span>
                  <b>{p.businessName}</b>
                  <em>
                    {a.id} · {date(a.history[0].at)}
                  </em>
                </span>
              </span>
              <span>
                {money(a.amount)}
                <em>{a.purpose}</em>
              </span>
              <span className="index">
                <em>Readiness</em>
                {v.readiness}
                <sup>/100</sup>
              </span>
              <span className="index">
                <em>Cash risk</em>
                {v.risk ?? "N/A"}
                {v.risk != null && <sup>/100</sup>}
              </span>
              <span>
                <Band a={v} />
              </span>
              <span className="state">
                {a.flags.length > 0 && <Flag size={14} fill="#bf512b" />}{" "}
                {a.status}
              </span>
              <ChevronRight size={16} />
            </Link>
          );
        })}
        {!list.length && (
          <div className="empty">
            No matching files.{" "}
            <button onClick={() => change("All")}>Clear filters</button>
          </div>
        )}
        <footer>
          Higher cash risk indicates more cash-flow stress. N/A means
          insufficient records. Scores are illustrative and never decide a loan.
        </footer>
      </section>
    </main>
  );
}

export function Assessment({ loan: a }) {
  const v = a.assessment;
  const [expanded, show] = useState(false);
  return (
    <section className="assessment">
      <div className="row">
        <Band a={v} />
        <small>DEMO RULES · HUMAN REVIEW</small>
      </div>
      <h2>{v.reason}</h2>
      <p>{v.next}</p>
      <div className="tally">
        {[
          ["Evidence readiness", v.readiness],
          ["Cash-flow risk", v.risk],
        ].map(([k, val]) => (
          <div key={k}>
            <div className="row">
              <b>{k}</b>
              <strong>{val == null ? "Unassessed" : val + "/100"}</strong>
            </div>
            <div className="track">
              <i style={{ width: (val || 0) + "%" }} />
            </div>
          </div>
        ))}
      </div>
      <button onClick={() => show(!expanded)}>
        {expanded ? "Hide breakdown" : "Explain both scores"}
      </button>
      {expanded && (
        <>
          <div className="tl-grid">
            {[v.parts, v.drivers].map((group, i) => (
              <div key={i}>
                {group.map(([k, points, max]) => (
                  <div className="line" key={k}>
                    <span>{k}</span>
                    <b>
                      {points} / {max}
                    </b>
                  </div>
                ))}
                {i === 1 && !group.length && (
                  <p>
                    Requires three readable months with positive total credits.
                  </p>
                )}
              </div>
            ))}
          </div>
          <p>
            Consistency loses 3 points per review finding except net outflows,
            down to zero. Incomplete document extraction gives zero consistency.
            Higher risk means more pressure on cash flow. This is not a default
            probability.
          </p>
          <p>
            Monthly net outflow frequency contributes up to 40 points, low net
            margin up to 35, and variation in credits up to 25. Two distant
            business captures trigger site review. Other gaps, exceptions or
            cash risk of 30+ trigger desk review.
          </p>
        </>
      )}
      {v.missing.length > 0 && (
        <p className="gaps">Outstanding · {v.missing.join(" • ")}</p>
      )}
    </section>
  );
}
export function Journal({ loan: a, run }) {
  const [kind, set] = useState("Note"),
    [note, edit] = useState("");
  return (
    <section className="journal">
      <h2>
        <LockKeyhole size={17} /> Staff notebook
      </h2>
      <p>
        Private to {a.bank}. {a.flags.length} open flags.
      </p>
      {!closed(a) && (
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            const target = Number(kind.split("-")[1]);
            if (
              await run("journal/" + a.id, {
                kind: target ? "Resolve" : kind,
                note,
                target: target || null,
              })
            ) {
              edit("");
              set("Note");
            }
          }}
        >
          <select
            aria-label="Staff action"
            value={kind}
            onChange={(e) => set(e.target.value)}
          >
            <option value="Note">Add internal note</option>
            <option value="Flag">Raise flag</option>
            {a.flags.map((f) => (
              <option key={f.id} value={"Resolve-" + f.id}>
                Resolve #{f.id} · {f.note.slice(0, 35)}
              </option>
            ))}
          </select>
          <textarea
            rows="3"
            value={note}
            onChange={(e) => edit(e.target.value)}
            required
            maxLength={900}
            placeholder="Describe the concern or how it was resolved…"
            aria-label="Private note"
          />
          <button disabled={!note.trim()}>Save staff entry</button>
        </form>
      )}
      {a.journal.map((j) => (
        <div className="journalItem" key={j.id}>
          <strong>
            {j.kind} #{j.id} {j.resolved ? " · resolved" : ""}
          </strong>
          <p>{j.note}</p>
          <em>
            {j.author} · {date(j.at)}
          </em>
        </div>
      ))}
    </section>
  );
}
export function Back({ lender }) {
  return (
    <Link
      className="back"
      to={lender ? "/lender-dashboard" : "/application-tracking"}
    >
      <ArrowLeft size={16} /> {lender ? "Back to queue" : "All applications"}
    </Link>
  );
}
