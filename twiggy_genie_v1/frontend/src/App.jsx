import { useEffect, useState } from "react";
import "./App.css";

const API = "https://twiggy-genie-k1no.onrender.com](https://twiggy-genie-k1no.onrender.com";

export default function App() {
  const [token, setToken] = useState("");
  const [profile, setProfile] = useState({
    name: "Raghu",
    diet: "veg",
    allergens: "peanut",
    budget: 500,
  });

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Hi! I'm Twiggy Genie. Tell me what you feel like eating (e.g., 'show restaurants', 'biryani', or click a quick button below).",
      tools: [],
    },
  ]);
  const [input, setInput] = useState("");
  const [restaurants, setRestaurants] = useState([]);
  const [selectedRest, setSelectedRest] = useState(null);
  const [menu, setMenu] = useState([]);
  const [cart, setCart] = useState({ items: [], total_amount: 0, user_budget: 500 });
  const [preview, setPreview] = useState(null);
  const [activeOrder, setActiveOrder] = useState(null);
  const [loading, setLoading] = useState(false);

  const authHeaders = token
    ? { "Content-Type": "application/json", Authorization: `Bearer ${token}` }
    : { "Content-Type": "application/json" };

  async function initUser(p = profile) {
    const res = await fetch(`${API}/api/test/token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: p.name,
        diet: p.diet,
        allergens: p.allergens
          .split(",")
          .map((a) => a.trim().toLowerCase())
          .filter(Boolean),
        budget: Number(p.budget) || 500,
      }),
    });
    const data = await res.json();
    setToken(data.token);
    setCart({ items: [], total_amount: 0, user_budget: data.budget });
    setPreview(null);
    return data.token;
  }

  useEffect(() => {
    initUser();
  }, []);

  function addMessage(role, text, tools = [], isError = false) {
    setMessages((prev) => [...prev, { role, text, tools, isError }]);
  }

  async function handleSearch(query = "") {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (query) params.set("cuisine", query);
      const res = await fetch(`${API}/api/restaurants?${params.toString()}`);
      const data = await res.json();
      setRestaurants(data);
      addMessage(
        "assistant",
        data.length
          ? `Found ${data.length} open restaurant(s). Click any restaurant to view its safe menu.`
          : "No open restaurants matched that filter.",
        ["search_restaurants"]
      );
    } catch {
      addMessage("assistant", "Could not reach backend API at :8000.", [], true);
    }
    setLoading(false);
  }

  async function handleOpenMenu(rest) {
    setSelectedRest(rest);
    const res = await fetch(`${API}/api/restaurants/${rest.id}/menu`, {
      headers: authHeaders,
    });
    const data = await res.json();
    setMenu(data.dishes || []);
    addMessage(
      "assistant",
      `Loaded menu for ${rest.name} (${(data.dishes || []).length} available dishes).`,
      ["get_menu"]
    );
  }

  async function handleAddToCart(dish) {
    const res = await fetch(`${API}/api/cart/add`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({ dish_id: dish.id, quantity: 1 }),
    });
    const data = await res.json();
    if (data.error) {
      addMessage("assistant", `Blocked by guardrail: ${data.error}`, ["add_to_cart"], true);
    } else {
      setCart(data);
      addMessage("assistant", `Added ${dish.name} (₹${dish.price}) to your cart.`, ["add_to_cart"]);
    }
  }

  async function handlePreviewOrder() {
    const res = await fetch(`${API}/api/orders/preview`, {
      method: "POST",
      headers: authHeaders,
    });
    const data = await res.json();
    if (data.error) {
      addMessage("assistant", data.error, ["preview_order"], true);
    } else {
      setPreview(data);
      addMessage(
        "assistant",
        `Preview ready! Total: ₹${data.total_amount}. Click "Confirm & Place Order" to proceed.`,
        ["preview_order"]
      );
    }
  }

  async function handlePlaceOrder() {
    if (!preview) return;
    const res = await fetch(`${API}/api/orders/place`, {
      method: "POST",
      headers: authHeaders,
      body: JSON.stringify({ confirmation_id: preview.confirmation_id }),
    });
    const data = await res.json();
    if (data.error) {
      addMessage("assistant", data.error, ["place_order"], true);
    } else {
      setActiveOrder(data);
      setPreview(null);
      setCart({ items: [], total_amount: 0, user_budget: cart.user_budget });
      addMessage("assistant", `Order ${data.order_id} placed! Status: ${data.status}`, ["place_order"]);
    }
  }

  async function handleTrackOrder() {
    if (!activeOrder) return;
    const res = await fetch(`${API}/api/orders/${activeOrder.order_id}`, {
      headers: authHeaders,
    });
    const data = await res.json();
    setActiveOrder(data);
    addMessage("assistant", `Order ${data.order_id} status: ${data.status}`, ["track_order"]);
  }

  async function handleSend(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text) return;
    setInput("");
    addMessage("user", text);

    const lower = text.toLowerCase();
    if (lower.includes("cart")) {
      addMessage(
        "assistant",
        `Your cart has ${cart.items.length} item(s), total ₹${cart.total_amount}.`,
        ["view_cart"]
      );
    } else if (lower.includes("preview") || lower.includes("checkout")) {
      await handlePreviewOrder();
    } else if (lower.includes("track")) {
      await handleTrackOrder();
    } else if (lower.includes("show") || lower.includes("restaurant") || lower.includes("open")) {
      await handleSearch("");
    } else {
      await handleSearch(text);
    }
  }

  return (
    <div className="app">
      <header className="header">
        <h1>Twiggy Genie</h1>
        <div className="profile-bar">
          <select
            value={profile.diet}
            onChange={(e) => setProfile({ ...profile, diet: e.target.value })}
          >
            <option value="veg">Veg</option>
            <option value="jain">Jain</option>
            <option value="egg">Egg</option>
            <option value="nonveg">Non-Veg</option>
          </select>
          <input
            placeholder="Allergens (comma)"
            value={profile.allergens}
            onChange={(e) => setProfile({ ...profile, allergens: e.target.value })}
          />
          <button onClick={() => initUser(profile)}>Apply Profile</button>
        </div>
      </header>

      <div className="layout">
        <section className="chat-panel">
          <div className="messages">
            {messages.map((m, i) => (
              <div key={i} className={`msg ${m.role} ${m.isError ? "error" : ""}`}>
                {m.tools?.length > 0 && (
                  <div className="tools">
                    {m.tools.map((t, j) => (
                      <span key={j} className="tool-badge">
                        {t}
                      </span>
                    ))}
                  </div>
                )}
                <p>{m.text}</p>
              </div>
            ))}
          </div>

          <div className="quick-actions">
            <button onClick={() => handleSearch("")}>Show Open Restaurants</button>
            <button onClick={() => handleSearch("South Indian")}>South Indian</button>
            <button onClick={() => handleSearch("North Indian")}>North Indian</button>
            <button onClick={() => handlePreviewOrder()}>Preview Order</button>
          </div>

          <form className="input-bar" onSubmit={handleSend}>
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask Twiggy Genie (e.g. 'show restaurants', 'biryani', 'preview')..."
            />
            <button type="submit" disabled={loading}>
              {loading ? "..." : "Send"}
            </button>
          </form>

          {restaurants.length > 0 && (
            <div className="grid-box">
              <h3>Open Restaurants ({restaurants.length})</h3>
              <div className="card-grid">
                {restaurants.map((r) => (
                  <div key={r.id} className="card" onClick={() => handleOpenMenu(r)}>
                    <strong>{r.name}</strong>
                    <small>
                      {r.cuisine} • ⭐ {r.rating} • {r.eta_min} min
                    </small>
                  </div>
                ))}
              </div>
            </div>
          )}

          {selectedRest && menu.length > 0 && (
            <div className="grid-box">
              <h3>{selectedRest.name} Menu</h3>
              <div className="card-grid">
                {menu.map((d) => (
                  <div key={d.id} className={`card ${!d.safe_for_user ? "unsafe" : ""}`}>
                    <strong>{d.name}</strong>
                    <small>
                      {d.diet} • ₹{d.price}
                      {d.allergens?.length ? ` • Allergens: ${d.allergens.join(", ")}` : ""}
                    </small>
                    <button onClick={() => handleAddToCart(d)}>
                      {d.safe_for_user ? "+ Add" : "Try Add (Test Guardrail)"}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>

        <aside className="side-panel">
          <h3>Cart (₹{cart.total_amount})</h3>
          {cart.items.length === 0 ? (
            <p className="muted">Your cart is empty.</p>
          ) : (
            <ul>
              {cart.items.map((item) => (
                <li key={item.dish_id}>
                  <span>
                    {item.name} × {item.quantity}
                  </span>
                  <strong>₹{item.subtotal}</strong>
                </li>
              ))}
            </ul>
          )}
          <button className="primary" onClick={handlePreviewOrder}>
            Preview Order
          </button>

          {preview && (
            <div className="box">
              <h4>Confirm Order</h4>
              <p>Total: ₹{preview.total_amount}</p>
              <p className="muted">ID: {preview.confirmation_id}</p>
              <button className="primary" onClick={handlePlaceOrder}>
                Confirm & Place Order
              </button>
            </div>
          )}

          {activeOrder && (
            <div className="box">
              <h4>Active Order: {activeOrder.order_id}</h4>
              <p>
                Status: <strong>{activeOrder.status}</strong>
              </p>
              <button onClick={handleTrackOrder}>Refresh Status</button>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
