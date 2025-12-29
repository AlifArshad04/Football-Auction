import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { apiFetch, connectSocket } from "./api";

const tabs = ["Dashboard", "Players", "Rounds", "Settings"];

function App() {
  const accent = "#f97316"; // orange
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
        <div style={{ fontWeight: "bold", color: accent }}>Admin Console — WS: {wsStatus}</div>
        <div>
          {user?.name} <button onClick={logout}>Logout</button>
        </div>
      </div>
      <div style={{ marginTop: 12 }}>
        {tabs.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            style={{
              marginRight: 8,
              fontWeight: tab === t ? "bold" : "normal",
              background: tab === t ? accent : "#eee",
              color: tab === t ? "#fff" : "#000",
              border: "none",
              padding: "6px 10px",
              borderRadius: 4,
              cursor: "pointer",
            }}
          >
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
            accent={accent}
            onRefresh={() => {
              fetchPlayers();
              fetchTeamsSummary();
              fetchState();
            }}
          />
        )}
        {tab === "Players" && <Players token={token} players={players} refresh={fetchPlayers} />}
        {tab === "Rounds" && <Rounds players={players} />}
        {tab === "Settings" && (
          <Settings
            token={token}
            accent={accent}
            onChange={() => {
              fetchPlayers();
              fetchTeamsSummary();
              fetchState();
            }}
          />
        )}
      </div>
    </div>
  );
}

function Dashboard({ token, auctionState, players, teamsSummary, accent, onRefresh }) {
  const [playerIdInput, setPlayerIdInput] = useState("");
  const [message, setMessage] = useState("");
  const [recentBids, setRecentBids] = useState([]);

  const currentPlayer = useMemo(
    () => players.find((p) => p.id === auctionState.current_player_id),
    [players, auctionState.current_player_id]
  );

  async function action(path, body) {
    setMessage("");
    try {
      await apiFetch(path, { method: "POST", body, token });
      loadRecentBids();
      onRefresh();
    } catch (e) {
      setMessage(e.message);
    }
  }

  async function loadRecentBids() {
    try {
      const data = await apiFetch("/auction/bids/recent", { token });
      setRecentBids(data);
    } catch (e) {
      console.error(e);
    }
  }

  useEffect(() => {
    loadRecentBids();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div>
      <h3>Live Auction</h3>
      <div style={{ border: `2px solid ${accent}`, padding: 12, marginBottom: 12, borderRadius: 6, background: "#fffaf5" }}>
        <div style={{ fontWeight: "bold" }}>
          Status: {auctionState.status || "IDLE"}{" "}
          {auctionState.last_event ? <span style={{ color: accent }}>({auctionState.last_event})</span> : null}
        </div>
        <div style={{ fontSize: 18, fontWeight: "bold", marginTop: 6 }}>
          Player: {currentPlayer?.name || "-"} ({auctionState.current_category || "-"})
        </div>
        <div>Base: {currentPlayer?.base_price ?? "-"} | Current: {auctionState.current_price ?? "-"}</div>
        <div>
          Leader Team: {auctionState.current_leader_team_name || auctionState.current_leader_team_id || "-"}
        </div>
      </div>
      <div style={{ marginTop: 8 }}>
        <h4>Recent Bids</h4>
        <ul style={{ border: "1px solid #eee", padding: 8, borderRadius: 6, background: "#fff" }}>
          {recentBids.map((b) => (
            <li key={b.id}>
              {b.team_name || b.team_id} bid {b.amount} on {b.player_name || b.player_id}
            </li>
          ))}
          {recentBids.length === 0 && <li>No bids yet</li>}
        </ul>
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

function Settings({ token, accent, onChange }) {
  const [basePrices, setBasePrices] = useState({ A: 10000, B: 5000, C: 3000 });
  const [csvFile, setCsvFile] = useState(null);
  const [teamName, setTeamName] = useState("");
  const [teamPassword, setTeamPassword] = useState("");
  const [purseTotal, setPurseTotal] = useState(120000);
  const [statusMsg, setStatusMsg] = useState("");

  useEffect(() => {
    loadBasePrices();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function loadBasePrices() {
    try {
      const data = await apiFetch("/admin/base_prices", { token });
      setBasePrices({ ...basePrices, ...data });
    } catch (e) {
      console.error(e);
    }
  }

  async function saveBasePrice(cat) {
    try {
      await apiFetch("/admin/base_prices", {
        method: "POST",
        body: { category: cat, base_price: Number(basePrices[cat]) },
        token,
      });
      setStatusMsg(`Updated base price for ${cat}`);
      onChange();
    } catch (e) {
      setStatusMsg(e.message);
    }
  }

  async function resetAuction() {
    try {
      await apiFetch("/admin/reset_auction", { method: "POST", token });
      setStatusMsg("Auction reset");
      onChange();
    } catch (e) {
      setStatusMsg(e.message);
    }
  }

  async function resetTeams() {
    try {
      await apiFetch("/admin/reset_teams", { method: "POST", token });
      setStatusMsg("Teams reset");
      onChange();
    } catch (e) {
      setStatusMsg(e.message);
    }
  }

  async function resetPlayers() {
    try {
      await apiFetch("/admin/reset_players", { method: "POST", token });
      setStatusMsg("Players reset to AVAILABLE");
      onChange();
    } catch (e) {
      setStatusMsg(e.message);
    }
  }

  async function importCsv() {
    if (!csvFile) {
      setStatusMsg("Select a CSV file first");
      return;
    }
    const formData = new FormData();
    formData.append("file", csvFile);
    try {
      const res = await fetch(`${import.meta.env.VITE_API_BASE}/admin/import_players_csv`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || "Import failed");
      setStatusMsg(`Imported ${data.created} players`);
      onChange();
    } catch (e) {
      setStatusMsg(e.message);
    }
  }

  async function saveTeam() {
    try {
      await apiFetch("/admin/teams", {
        method: "POST",
        body: { name: teamName, password: teamPassword, purse_total: Number(purseTotal) },
        token,
      });
      setStatusMsg("Team saved");
      onChange();
    } catch (e) {
      setStatusMsg(e.message);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", gap: 12 }}>
        {["A", "B", "C"].map((cat) => (
          <div key={cat} style={{ border: "1px solid #ddd", padding: 12, borderRadius: 6, flex: 1 }}>
            <h4 style={{ color: accent }}>Category {cat}</h4>
            <label>
              Base Price
              <input
                type="number"
                value={basePrices[cat] ?? ""}
                onChange={(e) => setBasePrices({ ...basePrices, [cat]: Number(e.target.value) })}
                style={{ width: "100%", marginTop: 4 }}
              />
            </label>
            <button onClick={() => saveBasePrice(cat)} style={{ marginTop: 8 }}>
              Save Base Price
            </button>
          </div>
        ))}
      </div>

      <div style={{ display: "flex", gap: 12 }}>
        <div style={{ border: "1px solid #ddd", padding: 12, borderRadius: 6, flex: 1 }}>
          <h4 style={{ color: accent }}>Import Players (CSV)</h4>
          <input type="file" accept=".csv" onChange={(e) => setCsvFile(e.target.files?.[0] || null)} />
          <p style={{ fontSize: 12 }}>CSV columns: name,category,base_price</p>
          <button onClick={importCsv} style={{ marginTop: 8 }}>
            Import
          </button>
        </div>
        <div style={{ border: "1px solid #ddd", padding: 12, borderRadius: 6, flex: 1 }}>
          <h4 style={{ color: accent }}>Manage Team</h4>
          <input
            placeholder="Team name"
            value={teamName}
            onChange={(e) => setTeamName(e.target.value)}
            style={{ width: "100%", marginBottom: 6 }}
          />
          <input
            placeholder="Password"
            value={teamPassword}
            onChange={(e) => setTeamPassword(e.target.value)}
            style={{ width: "100%", marginBottom: 6 }}
          />
          <input
            type="number"
            placeholder="Purse total"
            value={purseTotal}
            onChange={(e) => setPurseTotal(e.target.value)}
            style={{ width: "100%", marginBottom: 6 }}
          />
          <button onClick={saveTeam}>Save Team</button>
        </div>
        <div style={{ border: "1px solid #ddd", padding: 12, borderRadius: 6, flex: 1 }}>
          <h4 style={{ color: accent }}>Reset</h4>
          <button onClick={resetAuction}>Reset Auction (keep teams)</button>
          <button onClick={resetTeams} style={{ marginTop: 8 }}>
            Reset Teams
          </button>
          <button onClick={resetPlayers} style={{ marginTop: 8 }}>
            Reset Players (status to AVAILABLE)
          </button>
        </div>
      </div>
      {statusMsg && <div style={{ color: accent }}>{statusMsg}</div>}
    </div>
  );
}

function AdminTools({ token }) {
  const [importText, setImportText] = useState("");
  const [teamName, setTeamName] = useState("");
  const [teamPassword, setTeamPassword] = useState("");
  const [result, setResult] = useState("");

  async function resetAll() {
    try {
      await apiFetch("/admin/reset", { method: "POST", token });
      setResult("Reset complete");
    } catch (e) {
      setResult(e.message);
    }
  }

  async function importPlayers() {
    try {
      const lines = importText.split("\n").filter(Boolean);
      const players = lines.map((line) => {
        const [name, category, base_price] = line.split(",").map((s) => s.trim());
        return { name, category, base_price: Number(base_price) };
      });
      const res = await apiFetch("/admin/import_players", { method: "POST", body: { players }, token });
      setResult(`Imported ${res.created} players`);
    } catch (e) {
      setResult(e.message);
    }
  }

  async function saveTeam() {
    try {
      await apiFetch("/admin/teams", {
        method: "POST",
        body: { name: teamName, password: teamPassword },
        token,
      });
      setResult("Team saved");
    } catch (e) {
      setResult(e.message);
    }
  }

  return (
    <div style={{ border: "1px solid #ccc", padding: 12, borderRadius: 4 }}>
      <div style={{ display: "flex", gap: 12 }}>
        <div style={{ flex: 1 }}>
          <h4>Reset Auction</h4>
          <button onClick={resetAll}>Reset (delete bids, teams, players)</button>
        </div>
        <div style={{ flex: 1 }}>
          <h4>Import Players</h4>
          <textarea
            value={importText}
            onChange={(e) => setImportText(e.target.value)}
            rows={6}
            style={{ width: "100%" }}
            placeholder="name,category,base_price"
          />
          <button onClick={importPlayers} style={{ marginTop: 6 }}>
            Import CSV lines
          </button>
        </div>
        <div style={{ flex: 1 }}>
          <h4>Manage Team</h4>
          <input
            placeholder="Team name"
            value={teamName}
            onChange={(e) => setTeamName(e.target.value)}
            style={{ width: "100%", marginBottom: 6 }}
          />
          <input
            placeholder="Password"
            value={teamPassword}
            onChange={(e) => setTeamPassword(e.target.value)}
            style={{ width: "100%", marginBottom: 6 }}
          />
          <button onClick={saveTeam}>Save Team</button>
        </div>
      </div>
      {result && <div style={{ marginTop: 8, color: "#f97316" }}>{result}</div>}
    </div>
  );
}

const th = { borderBottom: "1px solid #ccc", textAlign: "left", padding: 6, background: "#fff3e6" };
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
