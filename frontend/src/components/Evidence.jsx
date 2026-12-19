import { useEffect, useState, useRef } from "react";
import { ScanLine, ArrowUpRight, X, MapPin } from "lucide-react";
import { api, money } from "../api";
import "../styles/evidence.css";

export default function Evidence({ scope }) {
  const [data, set] = useState(),
    [error, fail] = useState(""),
    [retry, again] = useState(0);
  useEffect(() => {
    let alive = true;
    api("evidence/" + scope)
      .then((d) => {
        if (alive) set(d);
      })
      .catch((e) => {
        if (alive) fail(e.message);
      });
    return () => {
      alive = false;
    };
  }, [scope, retry]);
  if (error)
    return (
      <section>
        {error}{" "}
        <button
          onClick={() => {
            fail("");
            again(retry + 1);
          }}
        >
          Retry
        </button>
      </section>
    );
  if (!data)
    return (
      <section aria-live="polite">
        <h2>
          <ScanLine />
          Reading evidence locally…
        </h2>
        <progress />{" "}
        <p>
          Scanning pages and video frames. First analysis can take a moment.
        </p>
      </section>
    );
  return <Results d={data} scope={scope} />;
}
function Results({ d, scope }) {
  const [tab, select] = useState("Findings"),
    [focus, pick] = useState(null);
  const modal = useRef();
  const open = (n) => {
    pick(d.sources[n - 1]);
    modal.current.showModal();
  };
  useEffect(() => {
    function view(e) {
      if (e.detail.scope === scope && d.sources[e.detail.ref - 1])
        open(e.detail.ref);
    }
    if (scope === "profile" && sessionStorage.getItem("sourceRef")) {
      const ref = Number(sessionStorage.getItem("sourceRef"));
      sessionStorage.removeItem("sourceRef");
      queueMicrotask(() => {
        if (modal.current && d.sources[ref - 1]) open(ref);
      });
    }
    window.addEventListener("source", view);
    return () => window.removeEventListener("source", view);
  });
  const refs = (ns) => (
    <div className="refs">
      {ns.map((n) => (
        <button key={n} onClick={() => open(n)} type="button">
          [{n}] {d.sources[n - 1].label} ↗
        </button>
      ))}
    </div>
  );
  const flags = d.checks.filter((c) => c.status !== "Match");
  const matches = d.checks.filter((c) => c.status === "Match");
  const periods = Object.entries(d.months);
  const peak = Math.max(
    1,
    ...periods.flatMap(([, v]) => [v.credits, v.debits]),
  );
  const total =
    periods.reduce((sum, [, v]) => sum + Math.round(v.net * 100), 0) / 100;
  const sources = d.sources;
  return (
    <section className="lab">
      <div className="labHero">
        <div className="row">
          <small>
            <ScanLine size={16} /> EVIDENCE LAB &nbsp; / &nbsp;{" "}
            {scope.toUpperCase()}
          </small>
          <span>Local analysis</span>
        </div>
        <h2>
          {flags.some((f) => f.status === "Review")
            ? "Clarification needed"
            : !matches.length
              ? "Evidence needs review"
              : "Review the source matches"}
        </h2>
        <div className="numbers">
          {[
            ["Extracted fields", d.facts.length],
            ["Matching checks", matches.length],
            ["Review flags", flags.filter((c) => c.status === "Review").length],
            ["Net cash flow", periods.length ? money(total) : "—"],
          ].map(([k, v]) => (
            <div key={k}>
              {k}
              <b>{v}</b>
            </div>
          ))}
        </div>
      </div>
      <div className="switch">
        {["Findings", "Cash flow", "Sources", "Fields"].map((t) => (
          <button
            type="button"
            key={t}
            aria-pressed={tab === t}
            onClick={() => select(t)}
          >
            {t}
          </button>
        ))}
      </div>
      <div className="labBody">
        {tab === "Findings" && (
          <>
            {d.location && (
              <p>
                <MapPin size={15} /> {d.location}
              </p>
            )}
            {!flags.length && (
              <p>
                No exceptions detected in supported fields. Check the original
                files for omissions.
              </p>
            )}
            {flags.map((f, i) => (
              <div className={"signal " + f.status} key={i}>
                <small>{f.status.toUpperCase()}</small>
                <b>{f.title}</b>
                <p>{f.detail}</p>
                {refs(f.refs)}
              </div>
            ))}
            <details>
              <summary>See {matches.length} matching checks</summary>
              {matches.map((f, i) => (
                <div className="signal" key={i}>
                  <b>{f.title}</b>
                  <p>{f.detail}</p>
                  {refs(f.refs)}
                </div>
              ))}
            </details>
            <p>
              Checks compare readable values. Multiple frames can describe one
              source. No identity authentication or credit prediction.
            </p>
          </>
        )}
        {tab === "Cash flow" && (
          <>
            <h3>Statement movements</h3>
            <p>
              Recognized CR and DR entries only. Deposits may include transfers.
              Check coverage before interpreting totals.
            </p>
            {!periods.length && (
              <p>No supported transactions. Use the format in Statement.pdf.</p>
            )}
            {periods.map(([month, v]) => (
              <div className="signal" key={month}>
                <div className="row">
                  <b>{month}</b>
                  <b style={{ color: v.net < 0 ? "#a7470f" : "#146856" }}>
                    Net {money(v.net)}
                  </b>
                </div>
                {["credits", "debits"].map((k) => (
                  <div key={k} className="flow">
                    <span>{k}</span>
                    <i
                      style={{
                        width: (100 * v[k]) / peak + "%",
                        background: k === "credits" ? "#139e86" : "#466ad9",
                      }}
                    />
                    <b>{money(v[k])}</b>
                  </div>
                ))}
                {refs(v.refs)}
              </div>
            ))}
            <details>
              <summary>{d.rows.length} transaction rows</summary>
              {d.rows.map((x, i) => (
                <div key={i} className="line">
                  {x.line}
                  {refs([x.ref])}
                </div>
              ))}
            </details>
          </>
        )}
        {tab === "Sources" && (
          <div className="sources">
            {sources.map((s) => (
              <button key={s.ref} type="button" onClick={() => open(s.ref)}>
                {s.preview && (
                  <img alt="" src={"data:image/jpeg;base64," + s.preview} />
                )}
                <small>
                  [{s.ref}] {s.method} · {s.label}
                </small>
                <b>{s.name} ↗</b>
              </button>
            ))}
          </div>
        )}
        {tab === "Fields" && (
          <>
            {!d.facts.length && (
              <p>No supported labels found. Check Sources for raw text.</p>
            )}
            {d.facts.map((f, i) => (
              <div key={i} className="line">
                <span>{f.label}</span>
                <b>{f.value}</b>
                {refs([f.ref])}
              </div>
            ))}
          </>
        )}
      </div>
      <dialog ref={modal}>
        {focus && (
          <>
            <div className="row">
              <b>
                [{focus.ref}] {focus.name} · {focus.label}
              </b>
              <button
                type="button"
                onClick={() => modal.current.close()}
                aria-label="Close source"
              >
                <X size={16} />
              </button>
            </div>
            <p>
              {focus.method}{" "}
              {focus.confidence != null
                ? " · " + focus.confidence + "% mean OCR confidence"
                : ""}{" "}
              {focus.media.seconds
                ? " · " + focus.media.seconds + "s clip"
                : ""}
            </p>
            {focus.warnings.map((w) => (
              <p key={w}>{w}</p>
            ))}
            <div className="tl-grid">
              {focus.preview && (
                <img
                  alt="Source preview"
                  src={"data:image/jpeg;base64," + focus.preview}
                />
              )}
              <pre>{focus.text || "No text extracted."}</pre>
            </div>
            {focus.media.gps && (
              <p>Embedded GPS {focus.media.gps.join(", ")}</p>
            )}
            <a target="_blank" rel="noreferrer" href={"/api/file/" + focus.id}>
              Open original <ArrowUpRight size={15} />
            </a>
          </>
        )}
      </dialog>
    </section>
  );
}
