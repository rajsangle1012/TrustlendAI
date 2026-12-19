import { useState, useEffect } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  Navigate,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { Layers, LogOut, Bell, RefreshCw } from "lucide-react";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import RoleSelection from "./pages/auth/RoleSelection";
import {
  BorrowerOnboarding,
  LenderOnboarding,
  Dashboard,
  NewApplication,
  Review,
} from "./pages/PortalPages";
import ChatWidget from "./components/chatbot/ChatWidget";
import { api } from "./api";
function Workspace() {
  const [user, set] = useState(),
    [error, err] = useState(""),
    [busy, wait] = useState(false);
  const path = useLocation().pathname,
    go = useNavigate();
  async function refresh() {
    try {
      set(await api("state"));
    } catch (e) {
      set(null);
      if (!e.message.includes("sign in")) err(e.message);
    }
  }
  useEffect(() => {
    void Promise.resolve().then(refresh);
  }, []);
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [path]);
  async function run(url, body, to, method) {
    if (busy) return;
    wait(true);
    err("");
    try {
      await api(url, body, method);
      await refresh();
      if (to) go(to);
      return true;
    } catch (e) {
      err(e.message);
    } finally {
      wait(false);
    }
  }
  const role = user?.role,
    lender = role === "lender",
    ready = user?.profile.completed;
  const home = "/" + role + "-dashboard",
    profile = "/" + role + "-onboarding";
  const start = !user
    ? "/login"
    : !role
      ? "/select-role"
      : ready
        ? home
        : profile;
  const props = { user, run };
  const loan = user?.loans.find((a) => path.endsWith("/" + a.id));
  return (
    <>
      {error && (
        <button className="error" role="alert" onClick={() => err("")}>
          {error} ×
        </button>
      )}
      {busy && <div className="veil">Saving and checking records…</div>}
      {user === undefined ? (
        <p>Opening workspace…</p>
      ) : !user ? (
        <Routes>
          <Route path="/login" element={<Login run={run} />} />
          <Route path="/register" element={<Register run={run} />} />
          <Route path="*" element={<Navigate replace to="/login" />} />
        </Routes>
      ) : (
        <>
          <header>
            <Link className="brand" to={start}>
              <Layers size={21} /> TrustLend<span>AI</span>
            </Link>
            <nav>
              {role && (
                <>
                  <NavLink to={home}>
                    {lender ? "Work queue" : "Overview"}
                  </NavLink>
                  <NavLink to={profile}>Profile</NavLink>
                  {!lender && (
                    <>
                      <NavLink to="/new-application">Apply</NavLink>
                      <NavLink to="/application-tracking">Applications</NavLink>
                    </>
                  )}
                  <NavLink to="/updates">
                    <Bell size={16} /> Updates
                  </NavLink>
                </>
              )}
            </nav>
            <button onClick={refresh} title="Refresh records">
              <RefreshCw size={16} />
            </button>
            <button onClick={() => run("logout", {}, "/login")}>
              <LogOut size={16} /> Sign out
            </button>
          </header>
          {!role ? (
            <RoleSelection run={run} />
          ) : (
            <>
              <Routes>
                <Route
                  path={profile}
                  element={
                    lender ? (
                      <LenderOnboarding {...props} />
                    ) : (
                      <BorrowerOnboarding {...props} />
                    )
                  }
                />
                <Route path={home} element={<Dashboard {...props} />} />
                <Route
                  path="/updates"
                  element={<Dashboard {...props} updates />}
                />
                {!lender && (
                  <>
                    <Route
                      path="/new-application"
                      element={
                        ready ? (
                          <NewApplication {...props} />
                        ) : (
                          <Navigate to={profile} />
                        )
                      }
                    />
                    <Route
                      path="/application-tracking"
                      element={<Dashboard {...props} tracking />}
                    />
                  </>
                )}
                <Route
                  path={lender ? "/lender-review/:id" : "/application/:id"}
                  element={
                    <Review
                      key={path + loan?.history.length}
                      {...props}
                      loan={loan}
                    />
                  }
                />
                <Route path="*" element={<Navigate replace to={start} />} />
              </Routes>
              <ChatWidget user={user} loan={loan} />
            </>
          )}
        </>
      )}
    </>
  );
}
export default function App() {
  return (
    <BrowserRouter>
      <Workspace />
    </BrowserRouter>
  );
}
