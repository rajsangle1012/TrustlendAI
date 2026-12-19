import { useState, useEffect, useRef } from "react";
import { MessageCircle, X, Send } from "lucide-react";
import { useNavigate, useLocation } from "react-router-dom";
import { api } from "../../api";
export default function ChatWidget({ user, loan }) {
  const [open, show] = useState(false),
    [log, set] = useState({});
  const go = useNavigate(),
    path = useLocation().pathname;
  const end = useRef();
  const key = loan?.id || "home",
    l = user.role === "lender",
    messages = log[key] || [];
  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [log, open, key]);
  async function ask(question) {
    const q = question.trim();
    if (!q) return;
    const scope = loan?.id || (l ? "workspace" : "profile");
    {
      const token = Date.now();
      set((prev) => ({
        ...prev,
        [key]: [...(prev[key] || []), { q, token, answer: "Retrieving…" }],
      }));
      try {
        const res = await api("ask/" + scope, { text: q });
        set((prev) => ({
          ...prev,
          [key]: prev[key].map((m) =>
            m.token === token
              ? {
                  q,
                  answer: res.text,
                  refs: res.refs,
                  mode: res.mode,
                  links: res.links,
                  scope,
                }
              : m,
          ),
        }));
      } catch (e) {
        set((prev) => ({
          ...prev,
          [key]: prev[key].map((m) =>
            m.token === token ? { q, answer: e.message } : m,
          ),
        }));
      }
      return;
    }
  }
  return (
    <aside>
      {open && (
        <section className="chat">
          <div className="row">
            <b>Tara · {l ? "Lender" : "Borrower"} guide</b>
            <button aria-label="Close" onClick={() => show(false)}>
              <X size={16} />
            </button>
          </div>
          <small>TARA • CASE GUIDE / {key}</small>
          <div className="messages">
            <p>
              {user.taraModel
                ? "NVIDIA configured · Evidence questions send text excerpts to NVIDIA. Synthetic data only."
                : "Local mode · No hosted inference."}{" "}
              Ask about next steps, evidence or status.
            </p>
            {messages.map(({ q, answer, refs, scope, mode, links }, i) => (
              <div key={i}>
                <b>{q}</b>
                <p>{answer}</p>
                <small>{mode}</small>
                {links?.map((id) => (
                  <button
                    key={id}
                    onClick={() => {
                      show(false);
                      go("/lender-review/" + id);
                    }}
                  >
                    {id} ↗
                  </button>
                ))}
                <div className="refs">
                  {refs?.map((ref) => (
                    <button
                      type="button"
                      key={ref}
                      onClick={() => {
                        if (
                          scope === "profile" &&
                          path !== "/borrower-dashboard"
                        ) {
                          go("/borrower-dashboard");
                          sessionStorage.setItem("sourceRef", String(ref));
                        } else
                          window.dispatchEvent(
                            new CustomEvent("source", {
                              detail: { ref, scope },
                            }),
                          );
                        show(false);
                      }}
                    >
                      [{ref}] Source
                    </button>
                  ))}
                </div>
              </div>
            ))}
            <div ref={end} />
          </div>
          <div>
            {l && !loan ? (
              <>
                <button onClick={() => ask("Which cases need site visits?")}>
                  Site visits
                </button>{" "}
                <button onClick={() => ask("Highest cash risk")}>
                  Cash risk
                </button>{" "}
                <button onClick={() => ask("Open flags")}>Flags</button>
              </>
            ) : !l && !loan && !user.profile.completed ? (
              <>
                <button onClick={() => ask("What is my current step?")}>
                  Current step
                </button>{" "}
                <button onClick={() => ask("Which PAN and Aadhaar files?")}>
                  KYC
                </button>{" "}
                <button onClick={() => ask("Which registration proof?")}>
                  Business
                </button>{" "}
                <button onClick={() => ask("How do I fill bank details?")}>
                  Bank
                </button>{" "}
                <button onClick={() => ask("How do I capture video?")}>
                  Camera
                </button>
              </>
            ) : (
              <>
                <button onClick={() => ask("Summarize this case")}>
                  Summary
                </button>{" "}
                <button onClick={() => ask("Why flagged?")}>Flags</button>{" "}
                <button onClick={() => ask("Cash flow")}>Cash flow</button>{" "}
                <button onClick={() => ask("Next steps?")}>Next steps</button>
                {loan && (
                  <button onClick={() => ask("Explain both scores")}>
                    Scores
                  </button>
                )}
                {l && loan && (
                  <button onClick={() => ask("Draft a request")}>
                    Draft request
                  </button>
                )}
              </>
            )}
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(e.target.question.value);
              e.target.reset();
            }}
          >
            <input
              aria-label="Question"
              name="question"
              placeholder="Ask Tara…"
            />
            <button className="primary" aria-label="Send">
              <Send size={16} />
            </button>
          </form>
        </section>
      )}
      <button
        className="launcher primary"
        aria-label="Toggle assistant"
        onClick={() => show(!open)}
      >
        {open ? <X /> : <MessageCircle />}
      </button>
    </aside>
  );
}
