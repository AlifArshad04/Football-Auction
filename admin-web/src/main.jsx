import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { apiFetch, connectSocket } from "./api";

const tabs = ["Dashboard", "Players", "Rounds"];

function App() {
  const [tab, setTab] = useState("Dashboard");
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [user, setUser] = useState(
    localStorage.getItem("user") ? JSON.parse(localStorage.getItem("user")) : null
  );
  const [loginError, setLoginError] = useState("");
  const [auctionState, setAuctionState] = useState({});
  const [players, setPlayers] = useState([]);
  const [teamsSummary, setTeamsSummary] = useState([]);
  const [wsStatus, setWsStatus] = useState("disconnected");

  const authed = Boolean(token);

  useEffect(() => {
    if (!authed) return;
    fetchPlayers();
    fetchTeamsSummary();
    fetchState();
    const ws = connectSocket((msg) => {
      if (msg.event === "AUCTION_STATE_UPDATED" || msg.event === "BID_PLACED" || msg.event === "PLAYER_SOLD" || msg.event === "PLAYER_UNSOLD") {
        setAuctionState(msg.data);
        fetchTeamsSummary();
      }
    });
    setWsStatus("connected");
    ws.onclose = () => setWsStatus("disconnected");
    return () => ws.close();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authed]);

  async function fetchPlayers() {
    try {
      const data = await apiFetch("/players", { token });
      setPlayers(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function fetchTeamsSummary() {
    try {
      const data = await apiFetch("/teams/summary", { token });
      setTeamsSummary(data);
    } catch (e) {
      console.error(e);
    }
  }

  async function fetchState() {
    try {
      const data = await apiFetch("/auction/state");
      setAuctionState(data);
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
      localStorage.setItem("user", JSON.stringify(data.team));
      setToken(data.token);
      setUser(data.team);
      setLoginError("");
    } catch (err) {
      setLoginError(err.message);
    }
  }

  function logout() {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    setToken("");
    setUser(null);
  }

  if (!authed) {
    return (
      <div style={{ fontFamily: "sans-serif", maxWidth: 400, margin: "40px auto" }}>
        <h2>Admin Login</h2>
        <form onSubmit={handleLogin}>
          <div style={{ marginBottom: 10 }}>
            <label>Name</label>
            <input name="name" style={{ width: "100%" }} />
          </div>
          <div style={{ marginBottom: 10 }}>
            <label>Password</label>
            <input type="password" name="password" style={{ width: "100%" }} />
          </div>
          <button type="submit">Login</button>
          {loginError && <div style={{ color: "red", marginTop: 8 }}>{loginError}</div>}
        </form>
      </div>
    );
  }

  return (
    <div style={{ fontFamily: "sans-serif", padding: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <div>
          <strong>Admin Console</strong> — WS: {wsStatus}
        </div>
        <div>
          {user?.name} <button onClick={logout}>Logout</button>
        </div>
      </div>
      <div style={{ marginTop: 12 }}>
        {tabs.map((t) => (
          <button key={t} onClick={() => setTab(t)} style={{ marginRight: 8, fontWeight: tab === t ? "bold" : "normal" }}>
            {t}
          </button>
        ))}
      </div>
      <div style={{ marginTop: 16 }}>
        {tab === "Dashboard" && (
          <Dashboard
            token={token}
            auctionState={auctionState}
            players={players}
            teamsSummary={teamsSummary}
            onRefresh={() => {
              fetchPlayers();
              fetchTeamsSummary();
              fetchState();
            }}
          />
        )}
        {tab === "Players" && <Players token={token} players={players} refresh={fetchPlayers} />}
        {tab === "Rounds" && <Rounds players={players} />}
      </div>
    </div>
  );
}

function Dashboard({ token, auctionState, players, teamsSummary, onRefresh }) {
  const [playerIdInput, setPlayerIdInput] = useState("");
  const [message, setMessage] = useState("");

  const currentPlayer = useMemo(
    () => players.find((p) => p.id === auctionState.current_player_id),
    [players, auctionState.current_player_id]
  );

  async function action(path, body) {
    setMessage("");
    try {
      await apiFetch(path, { method: "POST", body, token });
      onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  }

  return (
    <div>
      <h3>Live Auction</h3>
      <div style={{ border: "1px solid #ccc", padding: 12, marginBottom: 12 }}>
        <div>Status: {auctionState.status || "IDLE"}</div>
        <div>
          Player: {currentPlayer?.name || "-"} ({auctionState.current_category || "-"}) — Base/Current:{" "}
          {auctionState.current_price ?? "-"}
        </div>
        <div>Leader Team: {auctionState.current_leader_team_id || "-"}</div>
      </div>
      <div style={{ marginBottom: 8 }}>
        <input
          placeholder="Player ID"
          value={playerIdInput}
          onChange={(e) => setPlayerIdInput(e.target.value)}
          style={{ marginRight: 8 }}
        />
        <button onClick={() => action("/auction/admin/start_player", { player_id: Number(playerIdInput) })}>
          Start Player
        </button>
      </div>
      <div style={{ marginBottom: 8 }}>
        <button onClick={() => action("/auction/admin/pause")}>Pause</button>
        <button onClick={() => action("/auction/admin/resume")} style={{ marginLeft: 8 }}>
          Resume
        </button>
        <button onClick={() => action("/auction/admin/close_player", { outcome: "sold" })} style={{ marginLeft: 8 }}>
          Close as SOLD
        </button>
        <button onClick={() => action("/auction/admin/close_player", { outcome: "unsold" })} style={{ marginLeft: 8 }}>
          Close as UNSOLD
        </button>
        <button onClick={() => action("/auction/admin/next_player", {})} style={{ marginLeft: 8 }}>
          Next Player
        </button>
        <button onClick={() => action("/auction/admin/next_player", { reauction: true })} style={{ marginLeft: 8 }}>
          Next Unsold (Round 2)
        </button>
      </div>
      {message && <div style={{ color: "red" }}>{message}</div>}

      <h3>Teams</h3>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th style={th}>Team</th>
            <th style={th}>Spent</th>
            <th style={th}>Remaining</th>
            <th style={th}>Players</th>
            <th style={th}>Counts (A/B/C)</th>
            <th style={th}>Spend (A/B/C)</th>
            <th style={th}>Warnings</th>
          </tr>
        </thead>
        <tbody>
          {teamsSummary.map((t) => (
            <tr key={t.id}>
              <td style={td}>{t.name}</td>
              <td style={td}>{t.spent}</td>
              <td style={td}>{t.remaining}</td>
              <td style={td}>{t.total_players ?? "-"}</td>
              <td style={td}>
                A:{t.count_by_category?.A || 0} / B:{t.count_by_category?.B || 0} / C:{t.count_by_category?.C || 0}
              </td>
              <td style={td}>
                A:{t.spend_by_category?.A || 0} / B:{t.spend_by_category?.B || 0} / C:{t.spend_by_category?.C || 0}
              </td>
              <td style={td}>{deriveWarning(t)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Players({ token, players, refresh }) {
  const [filterCat, setFilterCat] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [form, setForm] = useState({ name: "", category: "A", base_price: 0 });
  const filtered = players.filter(
    (p) => (!filterCat || p.category === filterCat) && (!filterStatus || p.status === filterStatus)
  );

  async function createPlayer() {
    await apiFetch("/players", { method: "POST", body: form, token });
    setForm({ name: "", category: "A", base_price: 0 });
    refresh();
  }

  async function deletePlayer(id) {
    await apiFetch(`/players/${id}`, { method: "DELETE", token });
    refresh();
  }

  return (
    <div>
      <h3>Players</h3>
      <div style={{ marginBottom: 8 }}>
        <label>Category </label>
        <select value={filterCat} onChange={(e) => setFilterCat(e.target.value)}>
          <option value="">All</option>
          <option value="A">A</option>
          <option value="B">B</option>
          <option value="C">C</option>
        </select>
        <label style={{ marginLeft: 8 }}>Status </label>
        <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)}>
          <option value="">All</option>
          <option value="AVAILABLE">AVAILABLE</option>
          <option value="SOLD">SOLD</option>
          <option value="UNSOLD">UNSOLD</option>
          <option value="DISTRIBUTED">DISTRIBUTED</option>
        </select>
      </div>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr>
            <th style={th}>ID</th>
            <th style={th}>Name</th>
            <th style={th}>Cat</th>
            <th style={th}>Base</th>
            <th style={th}>Status</th>
            <th style={th}>Actions</th>
          </tr>
        </thead>
        <tbody>
          {filtered.map((p) => (
            <tr key={p.id}>
              <td style={td}>{p.id}</td>
              <td style={td}>{p.name}</td>
              <td style={td}>{p.category}</td>
              <td style={td}>{p.base_price}</td>
              <td style={td}>{p.status}</td>
              <td style={td}>
                <button onClick={() => deletePlayer(p.id)}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <h4 style={{ marginTop: 16 }}>Create Player</h4>
      <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
        <input
          placeholder="Name"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          style={{ flex: 1 }}
        />
        <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
          <option value="A">A</option>
          <option value="B">B</option>
          <option value="C">C</option>
        </select>
        <input
          type="number"
          placeholder="Base price"
          value={form.base_price}
          onChange={(e) => setForm({ ...form, base_price: Number(e.target.value) })}
          style={{ width: 120 }}
        />
        <button onClick={createPlayer}>Add</button>
      </div>
    </div>
  );
}

function Rounds({ players }) {
  const sold = players.filter((p) => p.status === "SOLD").length;
  const unsold = players.filter((p) => p.status === "UNSOLD");
  return (
    <div>
      <h3>Rounds</h3>
      <div>First round progress: Sold {sold} / {players.length}</div>
      <div style={{ marginTop: 8 }}>
        <strong>Unsold queue</strong>
        <ul>
          {unsold.map((p) => (
            <li key={p.id}>
              #{p.id} {p.name} ({p.category})
            </li>
          ))}
          {unsold.length === 0 && <li>None</li>}
        </ul>
      </div>
      <div style={{ marginTop: 8 }}>
        <strong>Second round queue</strong> (same as unsold list)
        <ul>
          {unsold.map((p) => (
            <li key={p.id}>
              #{p.id} {p.name} ({p.category})
            </li>
          ))}
          {unsold.length === 0 && <li>None</li>}
        </ul>
      </div>
    </div>
  );
}

const th = { borderBottom: "1px solid #ccc", textAlign: "left", padding: 6 };
const td = { borderBottom: "1px solid #eee", padding: 6 };

function deriveWarning(team) {
  if (team.remaining < 20000) return "Budget risk";
  if ((team.count_by_category?.A || 0) < 1) return "Need Cat A";
  if ((team.count_by_category?.B || 0) < 4) return "Need Cat B";
  if ((team.count_by_category?.C || 0) < 7) return "Need Cat C";
  return "";
}

const root = createRoot(document.getElementById("root"));
root.render(<App />);
