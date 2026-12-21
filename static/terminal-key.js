/* Adds "sign in with an SSH key" to the Terminal page. */
(function () {
  "use strict";
  const q = (id) => document.getElementById(id);
  if (!q("luser") || !q("connect") || typeof SSHKeyUI === "undefined") return;
  const row = q("luser").closest("p");
  const method = document.createElement("select");
  for (const [v, t] of [["password", "Password"], ["key", "SSH key"]]) { const o = document.createElement("option"); o.value = v; o.textContent = t; method.appendChild(o); }
  const ml = document.createElement("label"); ml.style.whiteSpace = "nowrap"; ml.append(" Sign in with ", method);
  row.insertBefore(ml, q("connect"));
  const keyBox = document.createElement("div"); keyBox.hidden = true;
  row.after(keyBox);
  const ui = SSHKeyUI.mount(keyBox, { passphrase: false, note: "If the key has a passphrase, the terminal asks for it." });
  method.onchange = () => { keyBox.hidden = method.value !== "key"; };

  function connectKey() {
    if (ws) return;
    const user = q("luser").value.trim();
    if (!/^[A-Za-z_][A-Za-z0-9_.-]{0,31}$/.test(user)) { alert("Invalid user name"); return; }
    let key = ui.getKey();
    if (!key.trim()) { alert("Choose or paste a private key."); return; }
    term.reset();
    fit.fit();
    const sock = new WebSocket(termUrl(user, "key"));   // 7.9.64: with keep=, like a password sign-in
    termWire(sock, "key", () => {
      sock.send(JSON.stringify({ type: "key", key }));
      key = ""; ui.clear();
    });
  }
  q("connect").onclick = () => (method.value === "key" ? connectKey() : connect());
})();
