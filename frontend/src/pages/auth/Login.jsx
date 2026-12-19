import { useRef, useState } from "react";
import poster from "../../assets/demo.jpg";
import { Link } from "react-router-dom";
import { ArrowRight, Layers, Play, X } from "lucide-react";
export default function Login({ register, run }) {
  return (
    <main className="entry">
      <div className="intro">
        <div className="brand">
          <Layers /> TrustLend<span>AI</span>
        </div>
        <div>
          <small>MSME LENDING &nbsp; / &nbsp; FIELD OPERATIONS</small>
          <h1>
            Which cases
            <br />
            need a <em>visit?</em>
          </h1>
          <p>
            Compare what a business declares with the records it shares. Follow
            each finding back to its source.
          </p>
        </div>
        {!register && <ProductDemo />}
        <span>Product demonstration · Fictional records only</span>
      </div>
      <div className="signin">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            run(
              "auth/" + (register ? "register" : "login"),
              Object.fromEntries(new FormData(e.currentTarget)),
              "/select-role",
            );
          }}
        >
          <small>
            TRUSTLEND AI &nbsp; / &nbsp;{" "}
            {register ? "BORROWER" : "ACCOUNT ACCESS"}
          </small>
          <h2>{register ? "Create borrower account" : "Welcome back"}</h2>
          <p>
            {register
              ? "Save your details once and apply to multiple lenders."
              : "Sign in with your borrower or lender email."}
          </p>
          {register && (
            <label>
              Full name
              <input required name="name" maxLength={90} />
            </label>
          )}
          <label>
            Email address
            <input
              required
              name="email"
              type="email"
              autoComplete="username"
              placeholder="name@example.com"
            />
          </label>
          <label>
            Password
            <input
              required
              name="password"
              type="password"
              autoComplete={register ? "new-password" : "current-password"}
              minLength={8}
              maxLength={128}
              placeholder="At least 8 characters"
            />
          </label>
          <button className="primary">
            {register ? "Create account" : "Sign in"}
            <ArrowRight size={18} />
          </button>
          <p>
            {register ? "Already registered? " : "New borrower? "}
            <Link to={register ? "/login" : "/register"}>
              {register ? "Sign in" : "Create account"}
            </Link>
          </p>
          {!register && (
            <>
              <div className="try">
                <small>FILL DEMO CREDENTIALS</small>
                {[
                  ["Lender", "lender1", "ReviewDemo8!"],
                  ["Borrower", "borrower01", "BorrowDemo8!"],
                ].map(([name, email, password]) => (
                  <button
                    type="button"
                    key={email}
                    onClick={(e) => {
                      const f = e.currentTarget.form.elements;
                      f.email.value = email + "@trustlend.test";
                      f.password.value = password;
                    }}
                  >
                    {name}
                  </button>
                ))}
              </div>
              <button
                type="button"
                className="demo"
                onClick={() => run("showcase", {}, "/lender-dashboard")}
              >
                Explore a sample lender case ↗
              </button>
            </>
          )}
        </form>
      </div>
    </main>
  );
}

function ProductDemo() {
  const modal = useRef(null);
  const [open, setOpen] = useState(false);
  const [failed, setFailed] = useState(false);
  const src = "/assets/trustlend-intro.mp4";
  return (
    <>
      <button
        className="watchIntro"
        type="button"
        aria-haspopup="dialog"
        onClick={() => {
          setFailed(false);
          setOpen(true);
          modal.current.showModal();
        }}
      >
        <span className="demoThumb">
          <img src={poster} alt="" />
          <span><Play size={18} fill="currentColor" /></span>
        </span>
        <span>Watch product demo<small>TrustLendAI walkthrough · 3:45</small></span>
      </button>
      <dialog
        ref={modal}
        className="introModal"
        aria-label="TrustLendAI product demo"
        onClick={(event) => {
          if (event.target === modal.current) modal.current.close();
        }}
        onClose={() => setOpen(false)}
      >
        <div>
          <div className="demoBar">
            TrustLendAI · Product demo
            <button type="button" aria-label="Close video" onClick={() => modal.current.close()}>
              <X size={21} />
            </button>
          </div>
          {open && (failed ? (
            <p>Playback unavailable. <a href={src} download>Download the video</a></p>
          ) : (
            <video controls playsInline autoPlay poster={poster} src={src}
              aria-label="TrustLendAI walkthrough" onError={() => setFailed(true)} />
          ))}
        </div>
      </dialog>
    </>
  );
}
