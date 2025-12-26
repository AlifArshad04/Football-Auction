import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { apiFetch, connectSocket } from "./api";

function App() {
  const accent = "#f97316"; // orange accent
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [team, setTeam] = useState(
    localStorage.getItem("team") ? JSON.parse(localStorage.getItem("team")) : null
  );
  const [auctionState, setAuctionState] = useState({});
  const [myTeamState, setMyTeamState] = useState(null);
  const [playersMap, setPlayersMap] = useState({});
  const [livePlayers, setLivePlayers] = useState([]);
  const [bids, setBids] = useState([]);
  const [wsStatus, setWsStatus] = useState("disconnected");
  const [bidInput, setBidInput] = useState("");
  const [bidError, setBidError] = useState("");
  const [loginError, setLoginError] = useState("");

  const authed = Boolean(token);

  useEffect(() => {
    if (!authed) return;
    fetchMyTeam();
    fetchAuctionState();
    fetchPlayers();
    fetchLivePlayers();
    fetchBids();
    const ws = connectSocket((msg) => {
      if (msg.event === "AUCTION_STATE_UPDATED" || msg.event === "BID_PLACED" || msg.event === "PLAYER_SOLD" || msg.event === "PLAYER_UNSOLD") {
        setAuctionState(msg.data);
        fetchMyTeam();
        fetchBids();
        fetchLivePlayers();
      }
    });
    setWsStatus("connected");
    ws.onclose = () => setWsStatus("disconnected");
    return () => ws.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authed]);

  async function fetchAuctionState() {
    try {
      const data = await apiFetch("/auction/state");
      setAuctionState(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function fetchMyTeam() {
    try {
      const data = await apiFetch("/teams/me", { token });
      setMyTeamState(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function fetchPlayers() {
    try {
      const data = await apiFetch("/players/public");
      const map = {};
      data.forEach((p) => (map[p.id] = p));
      setPlayersMap(map);
    } catch (e) {
      console.error(e);
    }
  }

  async function fetchLivePlayers() {
    try {
      const data = await apiFetch("/players/live");
      setLivePlayers(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function fetchBids() {
    try {
      const data = await apiFetch("/auction/bids/recent");
      setBids(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function handleLogin(e) {
    e.preventDefault();
    const form = new FormData(e.target);
    const name = form.get("name");
    const password = form.get("password");
    try {
      const data = await apiFetch("/auth/login", { method: "POST", body: { name, password } });
      localStorage.setItem("token", data.token);
      localStorage.setItem("team", JSON.stringify(data.team));
      setToken(data.token);
      setTeam(data.team);
      setLoginError("");
    } catch (err) {
      setLoginError(err.message);
    }
  }

  function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("team");
    setToken("");
    setTeam(null);
  }

  const currentPlayer =
    auctionState.current_player ||
    (auctionState.current_player_id ? playersMap[auctionState.current_player_id] : null);
  const minIncrement = useMemo(() => {
    if (!currentPlayer || auctionState.current_price == null) return 0;
    if (currentPlayer.category === "A") {
      return auctionState.current_price < 20000 ? 1000 : 2000;
    }
    return auctionState.current_price < 8000 ? 500 : 1000;
  }, [currentPlayer, auctionState.current_price]);

  async function placeBid() {
    setBidError("");
    const amount = Number(bidInput);
    if (!amount) return;
    try {
      await apiFetch("/auction/bid", { method: "POST", body: { amount }, token });
      setBidInput("");
    } catch (e) {
      setBidError(e.message);
    }
  }

  function addIncrement(multiplier = 1) {
    const base = auctionState.current_price || currentPlayer?.base_price || 0;
    const next = base + minIncrement * multiplier;
    setBidInput(next);
  }

  if (!authed) {
    return (
      <div style={{ fontFamily: "Inter, sans-serif", maxWidth: 420, margin: "40px auto", padding: 16, border: "1px solid #eee", borderRadius: 8 }}>
        <h2 style={{ color: accent, marginBottom: 12 }}>Team Login</h2>
        <form onSubmit={handleLogin} style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <label>
            <div style={{ fontSize: 12, color: "#444" }}>Name</div>
            <input name="name" style={{ width: "100%", padding: 8, borderRadius: 4, border: "1px solid #ccc" }} />
          </label>
          <label>
            <div style={{ fontSize: 12, color: "#444" }}>Password</div>
            <input type="password" name="password" style={{ width: "100%", padding: 8, borderRadius: 4, border: "1px solid #ccc" }} />
          </label>
          <button type="submit" style={{ background: accent, color: "#fff", padding: "10px 14px", border: "none", borderRadius: 6, cursor: "pointer" }}>
            Login
          </button>
          {loginError && <div style={{ color: "red", marginTop: 4 }}>{loginError}</div>}
        </form>
      </div>
    );
  }

  const remainingQuota = myTeamState
    ? {
        A: Math.max(1 - (myTeamState.counts?.A || 0), 0),
        B: Math.max(4 - (myTeamState.counts?.B || 0), 0),
        C: Math.max(7 - (myTeamState.counts?.C || 0), 0),
      }
    : {};

  return (
    <div style={{ fontFamily: "Inter, sans-serif", padding: 16, background: "#f8fafc", minHeight: "100vh" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <strong style={{ color: accent }}>Team Console</strong> — WS: {wsStatus}
        </div>
        <div>
          {team?.name} <button onClick={logout}>Logout</button>
        </div>
      </div>
      <div style={{ display: "flex", gap: 16, marginTop: 16 }}>
        <div style={{ flex: 2 }}>
          <h3 style={{ color: accent }}>Live Auction</h3>
          <div style={{ border: `2px solid ${accent}`, padding: 12, borderRadius: 8, background: "#fffaf5" }}>
            <div>Player: {currentPlayer?.name || "-"}</div>
            <div>
              Category: {currentPlayer?.category || "-"} | Base: {currentPlayer?.base_price || "-"}
            </div>
            <div>
              Current Price: {auctionState.current_price ?? "-"} | Leading:{" "}
              {auctionState.current_leader_team_id === team?.id ? "You" : "Other"}
            </div>
            <div>
              Status: {auctionState.status || "IDLE"}
              {auctionState.last_event ? ` (${auctionState.last_event})` : ""}
            </div>
            <div style={{ marginTop: 8 }}>
              <input
                type="number"
                value={bidInput}
                placeholder="Your bid"
                onChange={(e) => setBidInput(e.target.value)}
              />
              <button onClick={placeBid} style={{ marginLeft: 8 }}>
                Place Bid
              </button>
              <button onClick={() => addIncrement(1)} style={{ marginLeft: 8 }}>
                +min ({minIncrement})
              </button>
              <button onClick={() => addIncrement(2)} style={{ marginLeft: 8 }}>
                +2*min
              </button>
            </div>
            <div style={{ marginTop: 4 }}>
              Min increment: {minIncrement} | Remaining purse: {myTeamState?.purse_remaining ?? "-"}
            </div>
            {bidError && <div style={{ color: "red", marginTop: 6 }}>{bidError}</div>}
          </div>

          <h4 style={{ marginTop: 12 }}>Recent Bids</h4>
          <ul style={{ border: "1px solid #eee", borderRadius: 6, padding: 10, background: "#fff" }}>
            {bids.map((b) => (
              <li key={b.id}>
                {b.team_name || b.team_id} bid {b.amount} on {b.player_name || b.player_id}
              </li>
            ))}
            {bids.length === 0 && <li>No bids yet</li>}
          </ul>
        </div>

        <div style={{ flex: 1 }}>
          <h3 style={{ color: accent }}>My Team</h3>
          <div style={{ border: "1px solid #ccc", padding: 12, borderRadius: 8, background: "#fff" }}>
            <div>Purse: {myTeamState?.purse_remaining ?? "-"} / {myTeamState?.purse_total ?? "-"}</div>
            <div>
              Counts A/B/C: {myTeamState?.counts?.A || 0} / {myTeamState?.counts?.B || 0} /{" "}
              {myTeamState?.counts?.C || 0}
            </div>
            <div>Remaining quota A/B/C: {remainingQuota.A} / {remainingQuota.B} / {remainingQuota.C}</div>
            <div style={{ color: "red", marginTop: 6 }}>{deriveWarning(myTeamState)}</div>
          </div>
          <h4 style={{ marginTop: 12 }}>Live Player List</h4>
          <ul style={{ maxHeight: 200, overflowY: "auto", border: "1px solid #eee", padding: 8, borderRadius: 6, background: "#fff" }}>
            {livePlayers.map((p) => (
              <li key={p.id}>
                #{p.id} {p.name} ({p.category}) — Base {p.base_price}
              </li>
            ))}
            {livePlayers.length === 0 && <li>None</li>}
          </ul>
          <h4 style={{ marginTop: 12 }}>Squad</h4>
          <ul style={{ maxHeight: 300, overflowY: "auto", border: "1px solid #eee", padding: 8, borderRadius: 6, background: "#fff" }}>
            {myTeamState?.squad?.length
              ? myTeamState.squad.map((p) => (
                  <li key={p.id}>
                    {p.name} ({p.category}) — {p.price}
                  </li>
                ))
              : <li>No players yet</li>}
          </ul>
        </div>
      </div>
    </div>
  );
}

function deriveWarning(team) {
  if (!team) return "";
  if ((team.counts?.A || 0) < 1) return "Need at least 1 in A";
  if ((team.counts?.B || 0) < 4) return "Need at least 4 in B";
  if ((team.counts?.C || 0) < 7) return "Need at least 7 in C";
  if ((team.purse_remaining || 0) <= 0) return "No budget";
  return "";
}

const root = createRoot(document.getElementById("root"));
root.render(<App />);
