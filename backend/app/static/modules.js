document.addEventListener("DOMContentLoaded", async () => {
  if (!sessionStorage.getItem("harvestlink_access_token")) return;
  let user;
  try { user = await apiRequest("/api/v1/auth/me"); } catch { return; }

  const supplierPanel = document.querySelector("#supplier-section");
  const farmerPanel = document.querySelector("#farmer-section");
  const trustPanel = document.querySelector("#trust-section");
  supplierPanel.hidden = !["farmer", "trader", "aggregator"].includes(user.role);
  farmerPanel.hidden = user.role !== "farmer";
  trustPanel.hidden = false;

  const message = (id, text, error = false) => {
    const node = document.querySelector(id);
    node.textContent = text;
    node.classList.toggle("error-message", error);
    node.classList.toggle("success-message", !error);
  };
  const card = (title, lines) => {
    const node = document.createElement("article");
    node.className = "request-card";
    const h = document.createElement("h3");
    h.textContent = title;
    node.append(h);
    lines.forEach((line) => {
      const p = document.createElement("p");
      p.textContent = line;
      node.append(p);
    });
    return node;
  };

  async function refreshListings() {
    try {
      const rows = await apiRequest("/api/v1/supplier-listings");
      document.querySelector("#listing-list").replaceChildren(...rows.map((x) =>
        card(x.commodity + " · " + x.quantity + " " + x.unit, [
          x.location, x.quality_description,
          "Status: " + x.status + "; quality reviewed: " + (x.quality_verified ? "yes" : "no")
        ])
      ));
    } catch (e) { document.querySelector("#listing-list").textContent = e.message; }
  }
  document.querySelector("#listing-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    data.quantity = Number(data.quantity);
    if (data.price_per_unit) data.price_per_unit = Number(data.price_per_unit);
    else delete data.price_per_unit;
    try {
      await apiRequest("/api/v1/supplier-listings", {method:"POST", body:JSON.stringify(data)});
      form.reset();
      message("#listing-message", "Listing saved. It requires supplier verification and product-quality review before matching.");
      await refreshListings();
    } catch (e) { message("#listing-message", e.message, true); }
  });
  if (["farmer", "trader", "aggregator"].includes(user.role)) await refreshListings();

  async function refreshFarms() {
    try {
      const farms = await apiRequest("/api/v1/farmer/farms");
      const select = document.querySelector("#farm-select");
      select.replaceChildren(new Option("Select a farm", ""));
      farms.forEach((farm) => select.add(new Option(farm.farm_name + " — " + farm.location, String(farm.id))));
    } catch (e) { message("#farm-message", e.message, true); }
  }
  if (user.role === "farmer") {
    await refreshFarms();
    document.querySelector("#farm-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = Object.fromEntries(new FormData(form));
      data.farm_size = Number(data.farm_size);
      try {
        await apiRequest("/api/v1/farmer/farms", {method:"POST", body:JSON.stringify(data)});
        form.reset();
        message("#farm-message", "Farm profile saved.");
        await refreshFarms();
      } catch (e) { message("#farm-message", e.message, true); }
    });
    document.querySelector("#activity-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = Object.fromEntries(new FormData(form));
      const farmId = data.farm_id;
      delete data.farm_id;
      if (data.quantity) data.quantity = Number(data.quantity);
      else delete data.quantity;
      try {
        await apiRequest("/api/v1/farmer/farms/" + farmId + "/activities", {method:"POST", body:JSON.stringify(data)});
        form.reset();
        message("#activity-message", "Activity recorded; it remains unverified until evidence review.");
        await refreshFarms();
      } catch (e) { message("#activity-message", e.message, true); }
    });
    document.querySelector("#farmer-report-button").addEventListener("click", async () => {
      const out = document.querySelector("#farmer-report");
      try {
        out.textContent = JSON.stringify(await apiRequest("/api/v1/farmer/records/report"), null, 2);
      } catch (e) { out.textContent = e.message; }
      out.hidden = false;
    });
  }

  async function refreshVerifications() {
    try {
      const rows = await apiRequest("/api/v1/trust/verifications");
      document.querySelector("#verification-list").replaceChildren(...rows.map((x) =>
        card(x.verification_type + " · " + x.status, [x.evidence_reference, x.reviewer_note || "Awaiting review"])
      ));
    } catch (e) { document.querySelector("#verification-list").textContent = e.message; }
  }
  document.querySelector("#verification-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    try {
      await apiRequest("/api/v1/trust/verifications", {method:"POST", body:JSON.stringify(data)});
      form.reset();
      message("#verification-message", "Evidence submitted for administrator review.");
      await refreshVerifications();
    } catch (e) { message("#verification-message", e.message, true); }
  });
  await refreshVerifications();

  try {
    const rows = await apiRequest("/api/v1/opportunities");
    const list = document.querySelector("#opportunity-list");
    if (!rows.length) list.textContent = "No programme entries have been published yet.";
    else list.replaceChildren(...rows.map((x) => {
      const node = card(x.title, [
        x.description, "Eligibility: " + x.eligibility,
        "Source: " + x.source_name + " · Status: " + x.status,
        "Deadline: " + (x.deadline || "Not listed") + " · Verified: " + (x.verified_at || "Not recorded")
      ]);
      const link = document.createElement("a");
      link.href = x.source_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Open official source";
      node.append(link);
      return node;
    }));
  } catch (e) { document.querySelector("#opportunity-list").textContent = e.message; }

  if (user.role === "buyer") {
    document.querySelector("#buyer-match-section").hidden = false;
    const requests = await apiRequest("/api/v1/sourcing/requests");
    const list = document.querySelector("#buyer-match-list");
    list.replaceChildren(...requests.map((request) => {
      const node = card("Request #" + request.id + " · " + request.commodity, [
        request.quantity + " " + request.unit,
        request.sourcing_location + " → " + request.delivery_location,
        request.quality_specifications
      ]);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button-quiet";
      button.textContent = "Find verified suppliers";
      const output = document.createElement("div");
      button.addEventListener("click", async () => {
        button.disabled = true;
        button.textContent = "Checking listings…";
        output.replaceChildren();
        try {
          const matches = await apiRequest("/api/v1/sourcing/requests/" + request.id + "/matches");
          if (!matches.length) output.textContent = "No verified candidate currently meets all matching rules.";
          matches.forEach((m) => output.append(card(
            m.listing.commodity + " · " + m.listing.quantity + " " + m.listing.unit,
            [m.listing.location, m.listing.quality_description, m.match_status, ...m.checks]
          )));
          if (matches.length) {
            try {
              const agent = await apiRequest("/api/v1/agent/assist", {
                method:"POST", body:JSON.stringify({sourcing_request_id:request.id})
              });
              output.append(card("AI sourcing explanation", [agent.explanation]));
            } catch (e) { output.append(card("AI explanation unavailable", [e.message])); }
          }
        } catch (e) { output.textContent = e.message; }
        finally { button.disabled = false; button.textContent = "Find verified suppliers"; }
      });
      node.append(button, output);
      return node;
    }));
  }
});
