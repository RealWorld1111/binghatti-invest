/* binghatti-invest.com — catalog filters, source tracking, WhatsApp links, lead form, consent-gated pixels */
(function () {
  "use strict";
  var MB = window.BI || { lang: "en", page: "", track: {} };
  var T = MB.track || {};
  var store = {
    get: function (k) { try { return JSON.parse(sessionStorage.getItem(k) || localStorage.getItem(k) || "null"); } catch (e) { return null; } },
    set: function (k, v, persist) { try { sessionStorage.setItem(k, JSON.stringify(v)); if (persist) localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
  };

  /* 1. Remember where the visitor came from (utm / click ids), first touch wins */
  var src = store.get("bi_src");
  var q = new URLSearchParams(location.search);
  var keys = ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid"];
  var found = {};
  keys.forEach(function (k) { if (q.get(k)) found[k] = q.get(k).slice(0, 80); });
  if (Object.keys(found).length && !src) {
    found.landing = location.pathname;
    found.ts = new Date().toISOString();
    src = found;
    store.set("bi_src", src, true);
  }
  function refCode() {
    if (!src) return "";
    var s = src.utm_source || (src.gclid ? "google" : src.fbclid ? "meta" : "");
    var c = src.utm_campaign || "";
    return s ? (s + (c ? "/" + c : "")) : "";
  }

  /* 2. Conversion events (only fire into pixels that are loaded) */
  function track(name, params) {
    params = params || {};
    params.page = MB.page; params.lang = MB.lang;
    try { if (window.gtag) {
      window.gtag("event", name === "wa_click" ? "contact_whatsapp" : "generate_lead", params);
      var label = name === "wa_click" ? T.gads_wa_label : T.gads_form_label;
      if (T.gads && label) window.gtag("event", "conversion", { send_to: T.gads + "/" + label });
    } } catch (e) {}
    try { if (window.fbq) window.fbq("track", name === "wa_click" ? "Contact" : "Lead", { content_name: MB.page }); } catch (e) {}
    try { if (window.va) window.va("event", { name: name }); } catch (e) {}
  }

  /* 3. WhatsApp links: add the ad source to the prefilled text, count the click */
  document.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a[data-wa]");
    if (!a) return;
    var ref = refCode();
    if (ref && a.href.indexOf("ref%3A") === -1) {
      try {
        var u = new URL(a.href);
        u.searchParams.set("text", (u.searchParams.get("text") || "") + " (ref: " + ref + ")");
        a.href = u.toString();
      } catch (e) {}
    }
    track("wa_click", { ref: ref });
  }, true);

  /* 4. Sticky mobile button hides while the hero button is visible */
  var sticky = document.querySelector(".sticky-wa");
  var heroBtn = document.querySelector(".hero-cat .filters, .p-hero .btn-wa, .page-head");
  if (sticky && heroBtn && "IntersectionObserver" in window) {
    new IntersectionObserver(function (en) { sticky.classList.toggle("is-hidden", en[0].isIntersecting); }).observe(heroBtn);
  }


  /* 5. Catalog filters (home page) */
  var form = document.getElementById("filters"), list = document.getElementById("cards");
  if (form && list) {
    var cards = Array.prototype.slice.call(list.children);
    var found = document.getElementById("found"), nothing = document.getElementById("nothing");
    function plural(n, f) { n = Math.abs(n) % 100; if (n > 10 && n < 20) return f[2]; n %= 10; return n === 1 ? f[0] : (n > 1 && n < 5) ? f[1] : f[2]; }
    function fmt(n) { var s = String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); return MB.lang === "ru" ? s.replace(/,/g, "\u202f") : MB.lang === "de" ? s.replace(/,/g, ".") : s; }
    function label(p, u) {
      if (MB.lang === "ru") return "Найдено: " + p + " " + plural(p, ["проект", "проекта", "проектов"]) + ", " + fmt(u) + " " + plural(u, ["квартира", "квартиры", "квартир"]) + " в продаже";
      if (MB.lang === "de") return "Gefunden: " + p + (p === 1 ? " Projekt, " : " Projekte, ") + fmt(u) + (u === 1 ? " Einheit" : " Einheiten") + " im Verkauf";
      return "Found: " + p + (p === 1 ? " project, " : " projects, ") + fmt(u) + (u === 1 ? " home" : " homes") + " for sale";
    }
    function apply() {
      var f = {}; new FormData(form).forEach(function (v, k) { f[k] = v; });
      var lo = 0, hi = Infinity;
      if (f.budget) { var b = f.budget.split("-"); lo = +b[0] || 0; hi = b[1] ? +b[1] : Infinity; }
      var shown = [], units = 0;
      cards.forEach(function (c) {
        var price = +c.dataset.price, beds = (c.dataset.beds || "").split(" "), ok = true;
        if (f.area && c.dataset.area !== f.area) ok = false;
        if (f.budget && !(price >= lo && price < hi)) ok = false;
        if (f.beds) {
          if (f.beds === "4") ok = ok && beds.some(function (x) { return x === "ph" || (+x >= 4); });
          else ok = ok && beds.indexOf(f.beds) > -1;
        }
        if (f.ho && +c.dataset.ho > +f.ho) ok = false;
        c.hidden = !ok;
        if (ok) { shown.push(c); units += +c.dataset.units; }
      });
      var key = f.sort || "featured";
      shown.sort(function (a, b) {
        if (key === "featured") return (+a.dataset.feat - +b.dataset.feat) || (+a.dataset.price - +b.dataset.price);
        if (key === "handover") return (+a.dataset.hs - +b.dataset.hs) || (+a.dataset.price - +b.dataset.price);
        if (key === "units") return +b.dataset.units - +a.dataset.units;
        return +a.dataset.price - +b.dataset.price;
      });
      shown.forEach(function (c) { list.appendChild(c); });
      cards.forEach(function (c) { if (c.hidden) list.appendChild(c); });
      found.textContent = label(shown.length, units);
      nothing.hidden = shown.length > 0;
    }
    /* filters chosen by the visitor are kept for the back button; the default order (Tilal first) is never overridden by old saves */
    var FKEY = "bi_filters_v2";
    try { sessionStorage.removeItem("bi_f"); } catch (e) {}
    try { var saved = JSON.parse(sessionStorage.getItem(FKEY) || "null"); if (saved) Object.keys(saved).forEach(function (k) { if (form.elements[k]) form.elements[k].value = saved[k]; }); } catch (e) {}
    form.addEventListener("change", function () {
      apply();
      try { var f = {}; new FormData(form).forEach(function (v, k) { f[k] = v; }); sessionStorage.setItem(FKEY, JSON.stringify(f)); } catch (e) {}
    });
    apply();
  }

  /* 6. Lead form → /api/lead (delivered to Telegram); falls back to WhatsApp */
  document.querySelectorAll("form[data-lead]").forEach(function (form) {
    var status = form.querySelector(".form-status");
    var btn = form.querySelector("button[type=submit]");
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var fd = new FormData(form);
      var data = {};
      fd.forEach(function (v, k) { data[k] = String(v).trim(); });
      var phoneOk = (data.phone || "").replace(/\D/g, "").length >= 7;
      if (!data.name || !phoneOk) {
        status.textContent = MB.lang === "ru" ? "Укажите имя и телефон с кодом страны." : MB.lang === "de" ? "Bitte Name und Telefon mit Ländervorwahl angeben." : "Please enter your name and phone with country code.";
        status.className = "form-status is-error";
        return;
      }
      data.page = location.pathname; data.src = src || null;
      btn.disabled = true; status.className = "form-status"; status.textContent = form.getAttribute("data-sending");
      fetch("/api/lead", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function () {
          status.textContent = form.getAttribute("data-ok"); status.className = "form-status is-ok";
          form.reset(); track("lead_form", { ref: refCode() });
        })
        .catch(function () {
          var txt = [data.project, data.name, data.phone, data.email, data.budget, data.contact, data.message].filter(Boolean).join(" | ");
          var wa = "https://wa.me/971509202811?text=" + encodeURIComponent(txt + (refCode() ? " (ref: " + refCode() + ")" : ""));
          status.innerHTML = "";
          status.appendChild(document.createTextNode(form.getAttribute("data-fail") + " "));
          var a = document.createElement("a"); a.href = wa; a.target = "_blank"; a.rel = "noopener"; a.className = "text-link"; a.setAttribute("data-wa", "");
          a.textContent = "WhatsApp"; status.appendChild(a);
          status.className = "form-status is-error";
        })
        .finally(function () { btn.disabled = false; });
    });
  });

  /* 7. Consent-gated advertising pixels (only if IDs are configured) */
  var hasPixels = T.ga4 || T.gads || T.meta_pixel;
  function loadPixels() {
    if (window.__biPixels) return; window.__biPixels = true;
    var gid = T.ga4 || T.gads;
    if (gid) {
      var s = document.createElement("script"); s.async = true; s.src = "https://www.googletagmanager.com/gtag/js?id=" + gid; document.head.appendChild(s);
      window.dataLayer = window.dataLayer || []; window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag("js", new Date()); if (T.ga4) window.gtag("config", T.ga4); if (T.gads) window.gtag("config", T.gads);
    }
    if (T.meta_pixel) {
      !function (f, b, e, v, n, t, s) { if (f.fbq) return; n = f.fbq = function () { n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments); };
        if (!f._fbq) f._fbq = n; n.push = n; n.loaded = !0; n.version = "2.0"; n.queue = []; t = b.createElement(e); t.async = !0; t.src = v;
        s = b.getElementsByTagName(e)[0]; s.parentNode.insertBefore(t, s); }(window, document, "script", "https://connect.facebook.net/en_US/fbevents.js");
      window.fbq("init", T.meta_pixel); window.fbq("track", "PageView");
    }
  }
  if (hasPixels) {
    var choice = null; try { choice = localStorage.getItem("bi_consent"); } catch (e) {}
    if (choice === "yes") loadPixels();
    else if (choice !== "no") {
      var L = {
        en: ["This site uses cookies for statistics and advertising.", "Accept", "Decline", "Privacy policy", "/privacy/"],
        ru: ["Сайт использует cookies для статистики и рекламы.", "Принять", "Отклонить", "Политика конфиденциальности", "/ru/privacy/"],
        de: ["Diese Website nutzt Cookies für Statistik und Werbung.", "Akzeptieren", "Ablehnen", "Datenschutz", "/de/privacy/"]
      }[MB.lang] || [];
      var bar = document.createElement("div"); bar.className = "consent"; bar.setAttribute("role", "dialog");
      bar.innerHTML = '<p>' + L[0] + ' <a class="text-link" href="' + L[4] + '">' + L[3] + '</a></p><div><button type="button" data-c="yes">' + L[1] + '</button><button type="button" data-c="no">' + L[2] + '</button></div>';
      bar.addEventListener("click", function (ev) {
        var c = ev.target.getAttribute && ev.target.getAttribute("data-c"); if (!c) return;
        try { localStorage.setItem("bi_consent", c); } catch (e) {}
        if (c === "yes") loadPixels();
        bar.remove();
      });
      document.body.appendChild(bar);
    }
  }
})();
