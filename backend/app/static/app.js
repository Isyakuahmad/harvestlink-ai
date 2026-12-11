const API_ROOT = "/api/v1";
const TOKEN_KEY = "harvestlink_access_token";

const authView = document.querySelector("#auth-view");
const workspaceView = document.querySelector("#workspace-view");
const accountMenu = document.querySelector("#account-menu");
const accountName = document.querySelector("#account-name");
const loginForm = document.querySelector("#login-form");
const registerForm = document.querySelector("#register-form");
const requestForm = document.querySelector("#request-form");
const requestList = document.querySelector("#request-list");
const requestLoading = document.querySelector("#request-loading");
const emptyState = document.querySelector("#empty-state");
const listError = document.querySelector("#list-error");

function storedToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

function errorText(detail) {
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg).join(" ");
  }
  if (typeof detail === "string") {
    return detail;
  }
  return "The request could not be completed. Please try again.";
}

async function apiRequest(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const token = storedToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response;
  try {
    response = await fetch(path, { ...options, headers });
  } catch {
    throw new Error("Could not reach HarvestLink. Check your connection and try again.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    if (!response.ok) {
      throw new Error(`The server returned an error (${response.status}).`);
    }
  }
  if (!response.ok) {
    throw new Error(errorText(data?.detail));
  }
  return data;
}

function setBusy(button, busy, busyText) {
  if (!button.dataset.defaultText) {
    button.dataset.defaultText = button.textContent.trim();
  }
  button.disabled = busy;
  button.textContent = busy ? busyText : button.dataset.defaultText;
}

function clearMessage(element) {
  element.textContent = "";
}

function showAuth(mode = "login") {
  authView.hidden = false;
  workspaceView.hidden = true;
  accountMenu.hidden = true;
  const registering = mode === "register";
  loginForm.hidden = registering;
  registerForm.hidden = !registering;
  document.querySelector("#login-tab").classList.toggle("is-active", !registering);
  document.querySelector("#register-tab").classList.toggle("is-active", registering);
  document.querySelector("#login-tab").setAttribute("aria-selected", String(!registering));
  document.querySelector("#register-tab").setAttribute("aria-selected", String(registering));
  document.querySelector("#auth-title").textContent = registering
    ? "Create your account"
    : "Welcome back";
  document.querySelector("#auth-subtitle").textContent = registering
    ? "Set up an account to start managing sourcing requests."
    : "Log in to manage your sourcing activity.";
  clearMessage(document.querySelector("#login-error"));
  clearMessage(document.querySelector("#register-error"));
}

function formatStatus(status) {
  if (status === "received") {
    return "Received — awaiting supplier matching";
  }
  return status.replaceAll("_", " ");
}

function formatDate(value) {
  if (!value) {
    return "Not specified";
  }
  const [year, month, day] = value.split("-").map(Number);
  return new Intl.DateTimeFormat(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, day)));
}

function fact(label, value, extraClass = "") {
  const wrapper = document.createElement("div");
  if (extraClass) {
    wrapper.className = extraClass;
  }
  const term = document.createElement("dt");
  term.textContent = label;
  const description = document.createElement("dd");
  description.textContent = value;
  wrapper.append(term, description);
  return wrapper;
}

function requestCard(request) {
  const card = document.createElement("article");
  card.className = "request-card";

  const header = document.createElement("div");
  header.className = "request-card-header";
  const titleGroup = document.createElement("div");
  const title = document.createElement("h3");
  title.textContent = request.commodity;
  const created = document.createElement("p");
  created.className = "request-date";
  created.textContent = `Request #${request.id} · submitted ${formatDate(request.created_at.slice(0, 10))}`;
  titleGroup.append(title, created);

  const status = document.createElement("span");
  status.className = "status-pill";
  status.textContent = formatStatus(request.status);
  header.append(titleGroup, status);

  const facts = document.createElement("dl");
  facts.className = "request-facts";
  facts.append(
    fact("Quantity", `${request.quantity} ${request.unit}`),
    fact("Required by", formatDate(request.required_by)),
    fact("Sourcing from", request.sourcing_location),
    fact("Deliver to", request.delivery_location),
    fact("Quality specifications", request.quality_specifications, "quality-fact"),
  );
  card.append(header, facts);
  return card;
}

function renderRequests(requests) {
  requestList.replaceChildren(...requests.map(requestCard));
  emptyState.hidden = requests.length !== 0;
  document.querySelector("#request-count").textContent = String(requests.length);
}

async function refreshHealth() {
  const indicator = document.querySelector("#health-indicator");
  const label = document.querySelector("#health-label");
  indicator.classList.remove("is-healthy", "is-unhealthy");
  label.textContent = "Checking API health…";
  try {
    const health = await apiRequest("/health");
    const healthy = health.status === "ok";
    indicator.classList.toggle("is-healthy", healthy);
    indicator.classList.toggle("is-unhealthy", !healthy);
    label.textContent = healthy
      ? "API operational"
      : `API status: ${health.status || "unavailable"}`;
  } catch {
    indicator.classList.add("is-unhealthy");
    label.textContent = "API unavailable";
  }
}

async function refreshRequests() {
  requestLoading.hidden = false;
  listError.textContent = "";
  try {
    const requests = await apiRequest(`${API_ROOT}/sourcing/requests`);
    renderRequests(requests);
  } catch (error) {
    listError.textContent = error.message;
    requestList.replaceChildren();
    emptyState.hidden = true;
  } finally {
    requestLoading.hidden = true;
  }
}

async function enterWorkspace(user) {
  window.dispatchEvent(new CustomEvent("harvestlink:workspace-ready", {detail: user}));
  accountName.textContent = user.full_name;
  accountMenu.hidden = false;
  authView.hidden = true;
  workspaceView.hidden = false;
  await Promise.all([refreshHealth(), refreshRequests()]);
}

async function submitLogin(form, errorElement) {
  const button = form.querySelector('button[type="submit"]');
  setBusy(button, true, "Signing in…");
  clearMessage(errorElement);
  const values = Object.fromEntries(new FormData(form));
  try {
    const result = await apiRequest(`${API_ROOT}/auth/login`, {
      method: "POST",
      body: JSON.stringify(values),
    });
    sessionStorage.setItem(TOKEN_KEY, result.access_token);
    const user = await apiRequest(`${API_ROOT}/auth/me`);
    await enterWorkspace(user);
  } catch (error) {
    sessionStorage.removeItem(TOKEN_KEY);
    errorElement.textContent = error.message;
  } finally {
    setBusy(button, false, "");
  }
}

document.querySelector("#login-tab").addEventListener("click", () => showAuth("login"));
document.querySelector("#register-tab").addEventListener("click", () => showAuth("register"));

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  await submitLogin(loginForm, document.querySelector("#login-error"));
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = registerForm.querySelector('button[type="submit"]');
  const errorElement = document.querySelector("#register-error");
  setBusy(button, true, "Creating account…");
  clearMessage(errorElement);
  const values = Object.fromEntries(new FormData(registerForm));
  try {
    await apiRequest(`${API_ROOT}/auth/register`, {
      method: "POST",
      body: JSON.stringify(values),
    });
    const loginValues = {
      email: values.email,
      password: values.password,
    };
    const result = await apiRequest(`${API_ROOT}/auth/login`, {
      method: "POST",
      body: JSON.stringify(loginValues),
    });
    sessionStorage.setItem(TOKEN_KEY, result.access_token);
    const user = await apiRequest(`${API_ROOT}/auth/me`);
    await enterWorkspace(user);
  } catch (error) {
    sessionStorage.removeItem(TOKEN_KEY);
    errorElement.textContent = error.message;
  } finally {
    setBusy(button, false, "");
  }
});

requestForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = requestForm.querySelector('button[type="submit"]');
  const errorElement = document.querySelector("#request-error");
  const successElement = document.querySelector("#request-success");
  setBusy(button, true, "Submitting…");
  clearMessage(errorElement);
  clearMessage(successElement);
  const values = Object.fromEntries(new FormData(requestForm));
  values.quantity = Number(values.quantity);
  if (!values.required_by) {
    delete values.required_by;
  }
  try {
    await apiRequest(`${API_ROOT}/sourcing/requests`, {
      method: "POST",
      body: JSON.stringify(values),
    });
    requestForm.reset();
    successElement.textContent = "Request received. It is awaiting supplier matching.";
    await refreshRequests();
  } catch (error) {
    errorElement.textContent = error.message;
  } finally {
    setBusy(button, false, "");
  }
});

document.querySelector("#refresh-button").addEventListener("click", async (event) => {
  const button = event.currentTarget;
  setBusy(button, true, "Refreshing…");
  await Promise.all([refreshHealth(), refreshRequests()]);
  setBusy(button, false, "");
});

document.querySelector("#logout-button").addEventListener("click", () => {
  sessionStorage.removeItem(TOKEN_KEY);
  loginForm.reset();
  registerForm.reset();
  requestForm.reset();
  requestList.replaceChildren();
  showAuth("login");
});

async function restoreSession() {
  if (!storedToken()) {
    showAuth("login");
    return;
  }
  try {
    const user = await apiRequest(`${API_ROOT}/auth/me`);
    await enterWorkspace(user);
  } catch {
    sessionStorage.removeItem(TOKEN_KEY);
    showAuth("login");
  }
}

restoreSession();
