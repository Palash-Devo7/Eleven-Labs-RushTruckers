"use client";

import { useEffect, useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

function BarList({ items, labelKey, countKey }) {
  const max = Math.max(1, ...items.map((i) => i[countKey]));
  return (
    <div>
      {items.map((item) => (
        <div className="bar-row" key={item[labelKey] || "unknown"}>
          <div className="bar-label">{item[labelKey] || "Unknown"}</div>
          <div className="bar-track">
            <div
              className="bar-fill"
              style={{ width: `${(item[countKey] / max) * 100}%` }}
            />
          </div>
          <div className="bar-count">{item[countKey]}</div>
        </div>
      ))}
    </div>
  );
}

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [leads, setLeads] = useState([]);
  const [interactions, setInteractions] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const fetchOptions = { headers: { "ngrok-skip-browser-warning": "true" } };
      const [statsRes, leadsRes, interactionsRes] = await Promise.all([
        fetch(`${API_URL}/api/stats`, fetchOptions),
        fetch(`${API_URL}/api/leads`, fetchOptions),
        fetch(`${API_URL}/api/interactions`, fetchOptions),
      ]);
      if (!statsRes.ok || !leadsRes.ok || !interactionsRes.ok) {
        throw new Error("One or more API requests failed");
      }
      setStats(await statsRes.json());
      setLeads((await leadsRes.json()).leads);
      setInteractions((await interactionsRes.json()).interactions);
    } catch (e) {
      setError(
        `Could not reach the backend at ${API_URL}. Make sure the FastAPI server (and ngrok tunnel, if remote) is running. (${e.message})`
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  return (
    <div className="container">
      <h1>Rush Truck Centers — Voice AI Dashboard</h1>
      <p className="subtitle">
        Live leads, agent tool activity, and inventory stats.{" "}
        <button className="refresh" onClick={loadData}>
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </p>

      {error && <div className="error">{error}</div>}

      {stats && (
        <>
          <div className="cards">
            <div className="card">
              <div className="value">{stats.total_leads}</div>
              <div className="label">Leads Captured</div>
            </div>
            <div className="card">
              <div className="value">{stats.total_interactions}</div>
              <div className="label">Agent Tool Calls</div>
            </div>
            <div className="card">
              <div className="value">{stats.total_inventory.toLocaleString()}</div>
              <div className="label">Trucks in Inventory</div>
            </div>
            <div className="card">
              <div className="value">
                {stats.avg_price
                  ? `$${Math.round(stats.avg_price).toLocaleString()}`
                  : "—"}
              </div>
              <div className="label">Avg. Listing Price</div>
            </div>
          </div>

          <div className="grid-2">
            <div className="panel">
              <h2>Inventory by Make</h2>
              <BarList items={stats.inventory_by_make} labelKey="make" countKey="count" />
            </div>
            <div className="panel">
              <h2>Inventory by Condition / Unit Type</h2>
              <BarList items={stats.inventory_by_condition} labelKey="condition" countKey="count" />
              <div style={{ height: 12 }} />
              <BarList items={stats.inventory_by_unit_type} labelKey="unit_type" countKey="count" />
            </div>
          </div>

          {stats.interactions_by_tool.length > 0 && (
            <div className="panel" style={{ marginBottom: 32 }}>
              <h2>Agent Tool Calls by Type</h2>
              <BarList items={stats.interactions_by_tool} labelKey="tool_name" countKey="count" />
            </div>
          )}
        </>
      )}

      <div className="grid-2">
        <div className="panel">
          <h2>Recent Leads ({leads.length})</h2>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Phone</th>
                <th>Email</th>
                <th>Interest</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {leads.slice(0, 10).map((l) => (
                <tr key={l.id}>
                  <td>{l.name}</td>
                  <td>{l.phone}</td>
                  <td>{l.email}</td>
                  <td title={l.interest}>{l.interest}</td>
                  <td>{new Date(l.timestamp).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="panel">
          <h2>Recent Agent Activity ({interactions.length})</h2>
          <table>
            <thead>
              <tr>
                <th>Tool</th>
                <th>Result</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {interactions.slice(0, 10).map((i) => (
                <tr key={i.id}>
                  <td>{i.tool_name}</td>
                  <td title={i.result}>{i.result}</td>
                  <td>{new Date(i.timestamp).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
