import { useEffect, useMemo, useState } from "react";
import { api, clearSession, getDeviceId, getToken, setSession } from "./api.js";

const emptyRegister = {
  full_name: "",
  phone_number: "03",
  cnic_number: "",
  password: "",
  transaction_pin: "",
};

const emptyLogin = {
  phone_number: "03",
  password: "",
};

function formatMoney(value) {
  const n = Number(value ?? 0);
  return `PKR ${n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function fmtDate(value) {
  if (!value) return "-";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString();
}

function Message({ kind = "info", text }) {
  if (!text) return null;
  return <div className={`message ${kind}`}>{text}</div>;
}

export default function App() {
  const [token, setToken] = useState(getToken());
  const [mode, setMode] = useState("login");
  const [busy, setBusy] = useState(false);
  const [globalError, setGlobalError] = useState("");
  const [globalOk, setGlobalOk] = useState("");

  const [registerForm, setRegisterForm] = useState(emptyRegister);
  const [loginForm, setLoginForm] = useState(emptyLogin);

  const [profile, setProfile] = useState(null);
  const [wallet, setWallet] = useState(null);
  const [kyc, setKyc] = useState(null);
  const [ledger, setLedger] = useState([]);

  const [transfer, setTransfer] = useState({ receiver_phone: "03", amount: "", transaction_pin: "", note: "" });
  const [kycForm, setKycForm] = useState({ cnic_number: "", biometric_token: "" });
  const [health, setHealth] = useState("checking...");

  const deviceId = useMemo(() => getDeviceId(), []);
  const authed = Boolean(token);

  async function refreshAll(activeToken = token) {
    if (!activeToken) return;
    const [me, w, k, l] = await Promise.all([
      api("/users/me", { token: activeToken }),
      api("/wallets/me", { token: activeToken }),
      api("/kyc/status", { token: activeToken }),
      api("/wallets/ledger", { token: activeToken }),
    ]);
    setProfile(me);
    setWallet(w);
    setKyc(k);
    setLedger(Array.isArray(l) ? l : []);
    setKycForm((prev) => ({ ...prev, cnic_number: prev.cnic_number || k?.cnic_number || "" }));
  }

  useEffect(() => {
    api("/").then((d) => setHealth(d?.status || "ok")).catch(() => setHealth("backend unreachable"));
  }, []);

  useEffect(() => {
    if (!token) return;
    setBusy(true);
    setGlobalError("");
    refreshAll(token)
      .catch((err) => {
        setGlobalError(err.message || "Session expired. Please login again.");
        clearSession();
        setToken("");
        setProfile(null);
        setWallet(null);
        setKyc(null);
        setLedger([]);
      })
      .finally(() => setBusy(false));
  }, [token]);

  function onAuthSuccess(res) {
    setSession(res.access_token, res.device_id);
    setToken(res.access_token);
    setGlobalOk(res.message || "Authenticated.");
    setGlobalError("");
  }

  async function handleRegister(e) {
    e.preventDefault();
    setBusy(true);
    setGlobalError("");
    setGlobalOk("");
    try {
      const res = await api("/users/register", {
        method: "POST",
        body: { ...registerForm, device_id: deviceId },
      });
      onAuthSuccess(res);
      setRegisterForm(emptyRegister);
    } catch (err) {
      setGlobalError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleLogin(e) {
    e.preventDefault();
    setBusy(true);
    setGlobalError("");
    setGlobalOk("");
    try {
      const res = await api("/users/login", {
        method: "POST",
        body: { ...loginForm, device_id: deviceId },
      });
      onAuthSuccess(res);
      setLoginForm(emptyLogin);
    } catch (err) {
      setGlobalError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function logout() {
    clearSession();
    setToken("");
    setProfile(null);
    setWallet(null);
    setKyc(null);
    setLedger([]);
    setGlobalOk("Logged out on this browser.");
    setGlobalError("");
  }

  async function handleTransfer(e) {
    e.preventDefault();
    setBusy(true);
    setGlobalError("");
    setGlobalOk("");
    try {
      const res = await api("/wallets/transfer", {
        method: "POST",
        token,
        idempotencyKey: crypto.randomUUID(),
        body: {
          receiver_phone: transfer.receiver_phone,
          amount: Number(transfer.amount),
          transaction_pin: transfer.transaction_pin,
          note: transfer.note || null,
        },
      });
      setGlobalOk(`Transfer settled. ID: ${res.transfer_id}. New balance: ${formatMoney(res.sender_balance_after)}`);
      setTransfer({ receiver_phone: "03", amount: "", transaction_pin: "", note: "" });
      await refreshAll(token);
    } catch (err) {
      setGlobalError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleKyc(e) {
    e.preventDefault();
    setBusy(true);
    setGlobalError("");
    setGlobalOk("");
    try {
      const res = await api("/kyc/verify", {
        method: "POST",
        token,
        body: kycForm,
      });
      setKyc(res);
      setGlobalOk(`KYC status: ${res.status} (Tier ${res.kyc_tier}, limit ${formatMoney(res.daily_transfer_limit)}/day)`);
      await refreshAll(token);
    } catch (err) {
      setGlobalError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app">
      <div className="bg-orb orb-a" />
      <div className="bg-orb orb-b" />
      <header className="topbar">
        <div>
          <p className="eyebrow">Fintech P2P Core</p>
          <h1>Digital Wallet</h1>
          <p className="subtle">Secure transfers, KYC tiers, and a double-entry ledger.</p>
        </div>
        <div className="topbar-right">
          <div className={`pill ${health === "healthy" ? "ok" : "warn"}`}>
            <span className="dot" /> API: {health}
          </div>
          {authed && (
            <button className="btn ghost" onClick={logout} disabled={busy}>Log out</button>
          )}
        </div>
      </header>

      <main className="container">
        <Message kind="error" text={globalError} />
        <Message kind="ok" text={globalOk} />

        {!authed ? (
          <section className="auth-grid">
            <div className="panel hero">
              <p className="eyebrow">Built for the demo</p>
              <h2>Move money with confidence.</h2>
              <p className="subtle">
                This frontend connects to your FastAPI backend. Register to get a sandbox wallet
                (PKR 10,000 seed balance), verify KYC, and send P2P transfers.
              </p>
              <ul className="feature-list">
                <li><span>01</span> Single-device session binding</li>
                <li><span>02</span> PIN-protected P2P transfers</li>
                <li><span>03</span> Double-entry ledger history</li>
              </ul>
              <div className="device-note">
                <span className="label">This browser device ID</span>
                <code>{deviceId}</code>
              </div>
            </div>

            <div className="panel auth-card">
              <div className="tabs">
                <button className={mode === "login" ? "tab active" : "tab"} onClick={() => setMode("login")}>Login</button>
                <button className={mode === "register" ? "tab active" : "tab"} onClick={() => setMode("register")}>Create account</button>
              </div>

              {mode === "login" ? (
                <form className="form" onSubmit={handleLogin}>
                  <label>Phone number
                    <input value={loginForm.phone_number} onChange={(e) => setLoginForm({ ...loginForm, phone_number: e.target.value })} placeholder="03XXXXXXXXX" required />
                  </label>
                  <label>Password
                    <input type="password" value={loginForm.password} onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })} placeholder="Your password" required />
                  </label>
                  <button className="btn primary" type="submit" disabled={busy}>{busy ? "Please wait..." : "Login"}</button>
                  <p className="hint">Logging in binds your account to this device (single-device policy).</p>
                </form>
              ) : (
                <form className="form" onSubmit={handleRegister}>
                  <label>Full name
                    <input value={registerForm.full_name} onChange={(e) => setRegisterForm({ ...registerForm, full_name: e.target.value })} placeholder="Ayesha Khan" required />
                  </label>
                  <div className="row">
                    <label>Phone number
                      <input value={registerForm.phone_number} onChange={(e) => setRegisterForm({ ...registerForm, phone_number: e.target.value })} placeholder="03XXXXXXXXX" required />
                    </label>
                    <label>CNIC
                      <input value={registerForm.cnic_number} onChange={(e) => setRegisterForm({ ...registerForm, cnic_number: e.target.value })} placeholder="35202-1234567-1" required />
                    </label>
                  </div>
                  <div className="row">
                    <label>Password
                      <input type="password" value={registerForm.password} onChange={(e) => setRegisterForm({ ...registerForm, password: e.target.value })} placeholder="Min 8 characters" required />
                    </label>
                    <label>4-digit PIN
                      <input type="password" value={registerForm.transaction_pin} onChange={(e) => setRegisterForm({ ...registerForm, transaction_pin: e.target.value })} placeholder="1234" maxLength={4} required />
                    </label>
                  </div>
                  <button className="btn primary" type="submit" disabled={busy}>{busy ? "Creating..." : "Create account"}</button>
                  <p className="hint">Creates a PKR wallet with a PKR 10,000 sandbox seed balance.</p>
                </form>
              )}
            </div>
          </section>
        ) : (
          <section className="dashboard">
            <div className="stats">
              <div className="panel stat accent">
                <p className="label">Available balance</p>
                <p className="stat-value">{wallet ? formatMoney(wallet.balance) : "..."}</p>
                <p className="subtle">{wallet ? `${wallet.currency} wallet` : "Loading wallet"}</p>
              </div>
              <div className="panel stat">
                <p className="label">Account</p>
                <p className="stat-title">{profile?.full_name || "..."}</p>
                <p className="subtle">{profile?.phone_number || ""}</p>
              </div>
              <div className="panel stat">
                <p className="label">KYC status</p>
                <p className="stat-title">{kyc?.status || "..."}</p>
                <p className="subtle">Tier {kyc?.kyc_tier ?? "-"} · {kyc ? formatMoney(kyc.daily_transfer_limit) : "-"} / day</p>
              </div>
            </div>

            <div className="grid-2">
              <div className="panel">
                <div className="panel-head">
                  <div>
                    <p className="eyebrow">P2P transfer</p>
                    <h3>Send money</h3>
                  </div>
                  <span className="badge">PIN protected</span>
                </div>
                <form className="form" onSubmit={handleTransfer}>
                  <label>Receiver phone
                    <input value={transfer.receiver_phone} onChange={(e) => setTransfer({ ...transfer, receiver_phone: e.target.value })} placeholder="03XXXXXXXXX" required />
                  </label>
                  <div className="row">
                    <label>Amount (PKR)
                      <input type="number" min="1" step="0.01" value={transfer.amount} onChange={(e) => setTransfer({ ...transfer, amount: e.target.value })} placeholder="500.00" required />
                    </label>
                    <label>Transaction PIN
                      <input type="password" value={transfer.transaction_pin} onChange={(e) => setTransfer({ ...transfer, transaction_pin: e.target.value })} placeholder="4-digit PIN" maxLength={4} required />
                    </label>
                  </div>
                  <label>Note (optional)
                    <input value={transfer.note} onChange={(e) => setTransfer({ ...transfer, note: e.target.value })} placeholder="Lunch / rent / etc." maxLength={255} />
                  </label>
                  <button className="btn primary" type="submit" disabled={busy}>{busy ? "Processing..." : "Send transfer"}</button>
                  <p className="hint">Uses an Idempotency-Key header to prevent double-spend on retries.</p>
                </form>
              </div>

              <div className="panel">
                <div className="panel-head">
                  <div>
                    <p className="eyebrow">Compliance</p>
                    <h3>e-KYC verification</h3>
                  </div>
                  <span className={`badge ${kyc?.status === "VERIFIED" ? "good" : ""}`}>{kyc?.status || "..."}</span>
                </div>
                <div className="kyc-meta">
                  <div><span className="label">CNIC</span><strong>{kyc?.cnic_number || "-"}</strong></div>
                  <div><span className="label">Daily limit</span><strong>{kyc ? formatMoney(kyc.daily_transfer_limit) : "-"}</strong></div>
                  <div><span className="label">Verified at</span><strong>{fmtDate(kyc?.verified_at)}</strong></div>
                </div>
                <form className="form" onSubmit={handleKyc}>
                  <label>CNIC number
                    <input value={kycForm.cnic_number} onChange={(e) => setKycForm({ ...kycForm, cnic_number: e.target.value })} placeholder="35202-1234567-1" required />
                  </label>
                  <label>Biometric token (simulated)
                    <input value={kycForm.biometric_token} onChange={(e) => setKycForm({ ...kycForm, biometric_token: e.target.value })} placeholder="Enter NADRA-simulated token (min 10 chars)" required />
                  </label>
                  <button className="btn secondary" type="submit" disabled={busy}>{busy ? "Submitting..." : "Submit verification"}</button>
                  <p className="hint">Tier 0: PKR 50,000/day. Verified tier: higher limit (per backend rules).</p>
                </form>
              </div>
            </div>

            <div className="panel">
              <div className="panel-head">
                <div>
                  <p className="eyebrow">Double-entry ledger</p>
                  <h3>Recent activity</h3>
                </div>
                <button className="btn ghost small" onClick={() => refreshAll(token).catch((e) => setGlobalError(e.message))} disabled={busy}>Refresh</button>
              </div>
              {ledger.length === 0 ? (
                <p className="empty">No ledger entries yet. Make a transfer to see activity.</p>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Time</th>
                        <th>Type</th>
                        <th>Amount</th>
                        <th>Balance after</th>
                        <th>Transfer ID</th>
                      </tr>
                    </thead>
                    <tbody>
                      {ledger.map((e) => (
                        <tr key={e.id}>
                          <td>{fmtDate(e.created_at)}</td>
                          <td><span className={`type ${e.entry_type === "CREDIT" ? "credit" : "debit"}`}>{e.entry_type}</span></td>
                          <td className={e.entry_type === "CREDIT" ? "amt credit" : "amt debit"}>
                            {e.entry_type === "CREDIT" ? "+" : "-"}{formatMoney(e.amount)}
                          </td>
                          <td>{formatMoney(e.balance_after)}</td>
                          <td className="mono">{e.transfer_id}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </section>
        )}
      </main>

      <footer className="footer">
        <span>Backend: <code>http://127.0.0.1:8000</code></span>
        <span>Frontend: <code>http://127.0.0.1:5173</code></span>
      </footer>
    </div>
  );
}
