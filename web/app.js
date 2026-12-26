
let token = localStorage.getItem("twiggy_token");
let user = null;
let confirmationId = null;

const $ = id => document.getElementById(id);

function toast(t) {
    $("toast").textContent = t;
    $("toast").style.display = "block";

    setTimeout(() => {
        $("toast").style.display = "none";
    }, 3500);
}

async function api(path, opts = {}) {
    opts.headers = {
        ...(opts.headers || {}),
        ...(token ? { Authorization: "Bearer " + token } : {})
    };

    if (opts.body) {
        opts.headers["Content-Type"] = "application/json";
    }

    let r = await fetch(path, opts);
    let d = await r.json().catch(() => ({}));

    if (!r.ok) {
        throw Error(d.detail || d.error || "Request failed");
    }

    return d;
}

function showApp() {
    $("auth").classList.add("hidden");
    $("app").classList.remove("hidden");
    $("logout").classList.remove("hidden");
    loadMe();
}

function addMsg(text, who = "bot") {
    let el = document.createElement("div");
    el.className = "bubble " + who;
    el.textContent = text;

    $("messages").append(el);
    $("messages").scrollTop = $("messages").scrollHeight;
}

async function loadMe() {
    try {
        user = await api("/api/me");

        $("profile").textContent =
            `${user.full_name} • ${user.city}\n` +
            `Diet: ${user.diet}\n` +
            `Allergens: ${user.allergens.join(", ") || "None"}\n` +
            `Budget: ₹${user.default_budget}`;

        await loadCart();

    } catch (e) {
        logout();
    }
}


async function loadCart() {

    let c = await api("/api/cart");

    $("cart").innerHTML = "";

    if (!c.items.length) {
        $("cart").textContent = "Your cart is empty.";
        return;
    }

    for (let x of c.items) {

        let d = document.createElement("div");
        d.className = "cartrow";

        let left = document.createElement("span");
        left.textContent = `${x.name} × ${x.quantity}`;

        let right = document.createElement("b");
        right.textContent = "₹" + x.line_total;
        let deleteBtn = document.createElement("button");

        deleteBtn.type = "button";
        deleteBtn.textContent = "Delete";

        deleteBtn.style.background = "#dc3545";
        deleteBtn.style.color = "white";
        deleteBtn.style.border = "none";
        deleteBtn.style.padding = "7px 12px";
        deleteBtn.style.borderRadius = "6px";
        deleteBtn.style.cursor = "pointer";
        deleteBtn.onclick = async () => {

            let confirmDelete = confirm(
                `Do you want to remove ${x.name} from your cart?`
            );

            if (!confirmDelete) return;

            try {
                await api(
                    `/api/cart/items/${encodeURIComponent(x.dish_id)}`,
                    { method: "DELETE" }
                );

                toast("Item removed from your cart.");

                await loadCart();

            } catch (e) {
                toast(e.message);
            }
        };

        d.append(left, right, deleteBtn);

        $("cart").append(d);
    }

    let total = document.createElement("p");

    total.innerHTML = `<b>Total: ₹${c.total}</b>`;

    $("cart").append(total);
}


// --------------------------------------------------
// LOGOUT
// --------------------------------------------------

function logout() {
    token = null;
    user = null;

    localStorage.removeItem("twiggy_token");

    $("auth").classList.remove("hidden");
    $("app").classList.add("hidden");
    $("logout").classList.add("hidden");
}


// --------------------------------------------------
// LOGIN AND REGISTER TABS
// --------------------------------------------------

$("showLogin").onclick = () => {
    $("loginForm").classList.remove("hidden");
    $("registerForm").classList.add("hidden");

    $("showLogin").classList.add("active");
    $("showRegister").classList.remove("active");
};

$("showRegister").onclick = () => {
    $("registerForm").classList.remove("hidden");
    $("loginForm").classList.add("hidden");

    $("showRegister").classList.add("active");
    $("showLogin").classList.remove("active");
};


// --------------------------------------------------
// LOGIN
// --------------------------------------------------

$("loginForm").onsubmit = async e => {
    e.preventDefault();

    try {
        let d = Object.fromEntries(new FormData(e.target));

        let r = await api("/api/auth/login", {
            method: "POST",
            body: JSON.stringify(d)
        });

        token = r.token;

        localStorage.setItem("twiggy_token", token);

        showApp();

    } catch (e) {
        toast(e.message);
    }
};


// --------------------------------------------------
// REGISTER
// --------------------------------------------------

$("registerForm").onsubmit = async e => {
    e.preventDefault();

    try {
        let d = Object.fromEntries(new FormData(e.target));

        d.default_budget = Number(d.default_budget);

        d.allergens = d.allergens
            .split(",")
            .map(x => x.trim().toLowerCase())
            .filter(Boolean);

        let r = await api("/api/auth/register", {
            method: "POST",
            body: JSON.stringify(d)
        });

        token = r.token;

        localStorage.setItem("twiggy_token", token);

        showApp();

    } catch (e) {
        toast(e.message);
    }
};


// --------------------------------------------------
// REFRESH AND LOGOUT
// --------------------------------------------------

$("logout").onclick = logout;

$("refreshCart").onclick = () =>
    loadCart().catch(e => toast(e.message));


// --------------------------------------------------
// CHAT
// --------------------------------------------------

$("chatForm").onsubmit = async e => {
    e.preventDefault();

    let m = $("message").value.trim();

    if (!m) return;

    $("message").value = "";

    addMsg(m, "me");

    try {
        let r = await api("/api/chat", {
            method: "POST",
            body: JSON.stringify({ message: m })
        });

        addMsg(r.reply);

        if (r.cart) {
            await loadCart();
        }

        if (r.trace?.length) {
            let names = r.trace.map(t => t.tool).join(" → ");
            addMsg("Tool trace: " + names, "bot");
        }

    } catch (e) {
        addMsg("I couldn't complete that: " + e.message);
    }
};


// --------------------------------------------------
// ORDER PREVIEW
// --------------------------------------------------

$("preview").onclick = async () => {

    try {
        let r = await api("/api/orders/preview", {
            method: "POST"
        });

        confirmationId = r.confirmation_id;

        $("previewText").textContent =
            `Please review: ${r.cart.items.map(
                x => x.name + " × " + x.quantity
            ).join(", ")}. Total ₹${r.cart.total}. ` +
            "This confirmation expires in 5 minutes.";

        $("confirmation").classList.remove("hidden");

    } catch (e) {
        toast(e.message);
    }
};


// --------------------------------------------------
// CONFIRM AND PLACE ORDER
// --------------------------------------------------

$("place").onclick = async () => {

    if (!confirmationId) return;

    try {
        let r = await api("/api/orders/place", {
            method: "POST",
            body: JSON.stringify({
                confirmation_id: confirmationId
            })
        });

        confirmationId = null;

        $("confirmation").classList.add("hidden");

        addMsg(
            `Order placed: ${r.order_id}. ` +
            `Status: ${r.status}. ` +
            `Estimated time: ${r.eta_minutes} minutes.`
        );

        await loadCart();

    } catch (e) {
        toast(e.message);
    }
};


// --------------------------------------------------
// AUTOMATIC LOGIN SESSION CHECK
// --------------------------------------------------

if (token) {
    showApp();
}
