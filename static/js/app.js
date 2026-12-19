const $ = (s, el = document) => el.querySelector(s);
const form = $("#formulario");
const tipos = (window.CATALOGOS && window.CATALOGOS.tipos) || {};
const ciudades = (window.CATALOGOS && window.CATALOGOS.ciudades) || {};
const cubiertas = (window.CATALOGOS && window.CATALOGOS.cubiertas) || {};
const matCub = (window.CATALOGOS && window.CATALOGOS.materialesCubierta) || {};
let lastResult = null;
let lastDocx = null;

function toast(msg, err = false) {
  const t = $("#toast");
  t.hidden = false;
  t.classList.toggle("err", err);
  t.textContent = msg;
  clearTimeout(toast._id);
  toast._id = setTimeout(() => { t.hidden = true; }, 5500);
}
function num(v) {
  const n = parseFloat(String(v).replace(",", "."));
  return Number.isFinite(n) ? n : 0;
}
function fmt(x, d = 3) {
  if (x == null || Number.isNaN(x)) return "—";
  const n = Number(x);
  if (Math.abs(n) > 0 && Math.abs(n) < 0.001) return n.toExponential(2);
  if (Math.abs(n) >= 10000) return n.toLocaleString("es-CO", { maximumFractionDigits: 0 });
  return n.toLocaleString("es-CO", { maximumFractionDigits: d });
}
function errorRed(e) {
  const m = String((e && e.message) || e || "");
  if (m === "Failed to fetch") return "No hay conexión con el servidor. Ejecute iniciar.bat o lanzar.bat.";
  return m;
}
function slugNombre(s) {
  return String(s || "spcr").trim().toLowerCase().replace(/[^a-z0-9áéíóúñü]+/gi, "-").replace(/-+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "spcr";
}
function descargarBlob(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}
function b64aBlob(b64, mime) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], { type: mime });
}
function exigirProyecto(data) {
  for (const [k, et] of [
    ["nombre_proyecto", "el nombre del proyecto"],
    ["nombre_cliente", "el cliente"],
    ["direccion", "la dirección"],
    ["ciudad", "la ciudad"],
  ]) {
    if (!String(data[k] || "").trim()) {
      toast("Indique " + et + " para guardar o emitir la memoria.", true);
      form.elements[k]?.focus();
      return false;
    }
  }
  return true;
}

function notaTipo() {
  const t = tipos[$("#tipo_construccion").value];
  $("#nota-tipo").textContent = t ? t.nota : "";
  if ($("#tipo_construccion").value === "estadio") {
    const modo = $("#modo_geometria");
    if (modo && modo.value !== "estadio") {
      modo.value = "estadio";
      mostrarModo();
    }
  }
}

function mostrarModo() {
  const modo = ($("#modo_geometria") && $("#modo_geometria").value) || "edificio";
  const estadio = modo === "estadio";
  const be = $("#bloque-edificio");
  const bs = $("#bloque-estadio");
  const bc = $("#bloque-cubierta");
  if (be) be.hidden = estadio;
  if (bs) bs.hidden = !estadio;
  if (bc) bc.hidden = estadio;
  const nota = $("#nota-modo");
  if (nota) {
    nota.textContent = estadio
      ? "Cancha a cota baja, graderías a cota intermedia y torres de iluminación mucho más altas. La esfera rodante se evalúa sobre cancha y graderías."
      : "Un edificio se describe con L, W, H y la cubierta. Un estadio se describe con cancha, graderías a distinta cota y un número de torres mucho más altas que la cancha.";
  }
  if (estadio) {
    const cub = $("#tipo_cubierta");
    if (cub) cub.value = "estadio";
    const hz = $("#hz");
    if (hz && !hz.dataset.user) hz.value = "panico_medio";
    const sp = $("#servicio_publico");
    if (sp) sp.checked = true;
  } else if ($("#tipo_cubierta") && $("#tipo_cubierta").value === "estadio") {
    $("#tipo_cubierta").value = "plana";
  }
  mostrarCubierta();
}

function plantillaFifa() {
  const set = (n, v) => { const el = form.elements[n]; if (el) el.value = v; };
  set("modo_geometria", "estadio");
  set("tipo_construccion", "estadio");
  set("tipo_cubierta", "estadio");
  set("cancha_L", "105");
  set("cancha_W", "68");
  set("H_cancha", "0");
  set("forma_graderia", "4_lados");
  set("profundidad_graderia_m", "28");
  set("offset_cancha_m", "8");
  set("H_frente_graderia", "3");
  set("H_fondo_graderia", "18");
  set("n_torres", "4");
  set("H_torre", "45");
  set("retiro_torres_m", "8");
  set("colocacion_torres", "exteriores");
  set("personas", "25000");
  set("horas_ocupacion", "800");
  set("piso", "tierra");
  set("rf", "ordinario");
  set("hz", "panico_medio");
  set("metodo_captacion", "mixto");
  set("h_punta", "1.5");
  if ($("#torre_natural")) $("#torre_natural").checked = true;
  if ($("#malla_graderias")) $("#malla_graderias").checked = true;
  if ($("#servicio_publico")) $("#servicio_publico").checked = true;
  notaTipo();
  mostrarModo();
  toast("Plantilla FIFA cargada (105×68 m, 4 torres de 45 m). Pulse Analizar y diseñar.");
}
function aplicarCiudad() {
  const c = ciudades[$("#ciudad_ng").value];
  if (c && c.Ng) {
    $("#Ng").value = c.Ng;
    if (c.Td) $("#Td").value = c.Td;
  }
}

function payload() {
  const fd = new FormData(form);
  const data = {};
  for (const [k, v] of fd.entries()) data[k] = v;
  data.L = num(data.L); data.W = num(data.W); data.H = num(data.H);
  data.Ng = num(data.Ng); data.Td = num(data.Td);
  data.personas = num(data.personas);
  data.horas_ocupacion = num(data.horas_ocupacion);
  data.h_punta = num(data.h_punta);
  data.rho = num(data.rho);
  data.KS3 = num(data.KS3) || 1;
  data.KS2 = num(data.KS2) || 1;
  data.Uw_kV = num(data.Uw_kV) || 0;
  data.pendiente_deg = num(data.pendiente_deg);
  data.pendiente_pct = num(data.pendiente_pct);
  data.H_cumbrera = num(data.H_cumbrera);
  data.voladizo_m = num(data.voladizo_m);
  data.L_cumbrera = num(data.L_cumbrera);
  data.n_dientes = num(data.n_dientes);
  data.H_diente_alto = num(data.H_diente_alto);
  data.flecha_m = num(data.flecha_m);
  data.radio_boveda = num(data.radio_boveda);
  data.W1 = num(data.W1);
  data.W2 = num(data.W2);
  data.espesor_cubierta_mm = num(data.espesor_cubierta_mm);
  data.n_salientes = num(data.n_salientes);
  data.h_saliente_m = num(data.h_saliente_m);
  data.cancha_L = num(data.cancha_L);
  data.cancha_W = num(data.cancha_W);
  data.H_cancha = num(data.H_cancha);
  data.profundidad_graderia_m = num(data.profundidad_graderia_m);
  data.offset_cancha_m = num(data.offset_cancha_m);
  data.H_frente_graderia = num(data.H_frente_graderia);
  data.H_fondo_graderia = num(data.H_fondo_graderia);
  data.n_torres = num(data.n_torres);
  data.H_torre = num(data.H_torre);
  data.retiro_torres_m = num(data.retiro_torres_m);
  data.torre_natural = !!$("#torre_natural")?.checked;
  data.malla_graderias = !!$("#malla_graderias")?.checked;
  data.tiene_spd = $("#tiene_spd").checked;
  data.servicio_publico = $("#servicio_publico").checked;
  data.cultural = $("#cultural").checked;
  data.asimetrico = !!$("#asimetrico")?.checked;
  data.cubierta_natural = !!$("#cubierta_natural")?.checked;
  data.admite_perforacion = !!$("#admite_perforacion")?.checked;
  data.linea_energia = {
    Lc: num(data.energia_Lc), Ci: data.energia_Ci, Ct: data.energia_Ct,
    apantallada: !!form.elements.energia_apantallada?.checked,
  };
  data.linea_telecom = {
    Lc: num(data.telecom_Lc), Ci: data.telecom_Ci, Ct: data.telecom_Ct,
    apantallada: !!form.elements.telecom_apantallada?.checked,
  };
  return data;
}

function cargarEjemplo() {
  if (($("#modo_geometria") && $("#modo_geometria").value === "estadio") || $("#tipo_construccion").value === "estadio") {
    const set = (n, v) => { const el = form.elements[n]; if (el) el.value = v; };
    set("nombre_proyecto", "SPCR Estadio — Cancha FIFA y 4 torres");
    set("nombre_cliente", "Club Deportivo Ejemplo");
    set("direccion", "Av. del Deporte 100");
    set("ciudad", "Medellín");
    set("departamento", "Antioquia");
    set("ingeniero", "Ingeniero electricista responsable");
    plantillaFifa();
    toast("Ejemplo de estadio cargado. Pulse Analizar y diseñar.");
    return;
  }
  const set = (n, v) => { const el = form.elements[n]; if (el) el.value = v; };
  set("nombre_proyecto", "SPCR Nave industrial — Bodega El Recreo");
  set("nombre_cliente", "Industrias Andinas S.A.S.");
  set("direccion", "Calle 13 No. 45-20");
  set("ciudad", "Medellín");
  set("departamento", "Antioquia");
  set("tipo_construccion", "industrial");
  set("L", "48"); set("W", "28"); set("H", "8");
  set("tipo_cubierta", "dos_aguas");
  set("pendiente_modo", "angulo");
  set("pendiente_deg", "20");
  set("pendiente_eje", "L");
  set("voladizo_m", "0.4");
  set("material_cubierta", "teja");
  set("n_salientes", "2");
  set("h_saliente_m", "1.5");
  set("ciudad_ng", "medellin"); set("Ng", "12"); set("Td", "100");
  set("emplazamiento", "aislada"); set("ambiente", "suburbano");
  set("personas", "40"); set("horas_ocupacion", "3500");
  set("piso", "concreto" in {} ? "concreto" : "tierra");
  set("rf", "alto"); set("rp", "manual"); set("hz", "bajo_panico");
  set("energia_Lc", "400"); set("telecom_Lc", "200");
  set("metodo_captacion", "mixto"); set("material", "cobre");
  set("tierra", "mixto"); set("h_punta", "1.5"); set("rho", "80");
  set("ingeniero", "Ingeniero electricista responsable");
  notaTipo(); aplicarCiudad(); mostrarCubierta();
  toast("Ejemplo cargado (nave a dos aguas). Pulse Analizar y diseñar.");
}

function mostrarCubierta() {
  const tipo = ($("#tipo_cubierta") && $("#tipo_cubierta").value) || "plana";
  if (tipo === "estadio" && $("#modo_geometria") && $("#modo_geometria").value !== "estadio") {
    $("#modo_geometria").value = "estadio";
    mostrarModo();
    return;
  }
  const modo = ($("#pendiente_modo") && $("#pendiente_modo").value) || "angulo";
  const info = cubiertas[tipo] || {};
  const nota = $("#nota-cubierta");
  if (nota) nota.textContent = info.nota || "";
  const lblH = $("#lbl-H");
  if (lblH) {
    const first = lblH.childNodes[0];
    if (first && first.nodeType === 3) {
      first.textContent = tipo === "plana" ? "Alto H (m)" : "Alto de alero H (m)";
    }
  }
  document.querySelectorAll(".campo-cubierta").forEach((el) => {
    const para = (el.getAttribute("data-para") || "").split(/\s+/).filter(Boolean);
    const modoReq = el.getAttribute("data-modo");
    let ok = !para.length || para.includes(tipo);
    if (ok && modoReq) {
      if (modoReq === "cota") ok = modo === "cota" || tipo === "boveda";
      else ok = modo === modoReq;
    }
    el.hidden = tipo === "plana" ? (para.length > 0) : !ok;
  });
  const wrapA = $("#wrap-asimetrico");
  if (wrapA) wrapA.hidden = tipo !== "dos_aguas" || !$("#asimetrico")?.checked;
  const mat = matCub[$("#material_cubierta")?.value] || {};
  const nm = $("#nota-material-cubierta");
  if (nm) nm.textContent = mat.nota || "";
}

async function analizar() {
  const data = payload();
  const btn = $("#btn-calcular");
  btn.disabled = true; btn.textContent = "Calculando…";
  try {
    const res = await fetch("/api/analizar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const type = res.headers.get("content-type") || "";
    if (!type.includes("json")) throw new Error("El servidor no respondió.");
    const js = await res.json();
    if (!js.ok) throw new Error(js.error || "Error");
    lastResult = js.resultado;
    render(js.resultado);
    toast("Análisis listo.");
  } catch (e) { toast(errorRed(e), true); }
  finally { btn.disabled = false; btn.textContent = "Analizar y diseñar"; }
}

async function memoria() {
  const data = payload();
  for (const [k, et] of [["nombre_proyecto","el nombre del proyecto"],["nombre_cliente","el cliente"],["direccion","la dirección"],["ciudad","la ciudad"]]) {
    if (!String(data[k] || "").trim()) { toast("Indique " + et + ".", true); form.elements[k]?.focus(); return; }
  }
  const btn = $("#btn-word");
  btn.disabled = true; btn.textContent = "Redactando…";
  try {
    const res = await fetch("/api/reporte", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const t = res.headers.get("content-type") || "";
      let msg = "No se pudo generar la memoria.";
      if (t.includes("json")) msg = (await res.json()).error || msg;
      throw new Error(msg);
    }
    const blob = await res.blob();
    descargarBlob(blob, `Memoria_SPCR_${slugNombre(data.nombre_proyecto)}.docx`);
    toast("Memoria descargada.");
  } catch (e) { toast(errorRed(e), true); }
  finally { btn.disabled = false; btn.textContent = "Memoria Word"; }
}

async function planoDxf() {
  const data = payload();
  for (const [k, et] of [["nombre_proyecto","el nombre del proyecto"],["nombre_cliente","el cliente"],["direccion","la dirección"],["ciudad","la ciudad"]]) {
    if (!String(data[k] || "").trim()) { toast("Indique " + et + ".", true); form.elements[k]?.focus(); return; }
  }
  const btn = $("#btn-dxf");
  if (!btn) return;
  btn.disabled = true; btn.textContent = "Trazando plano…";
  try {
    const res = await fetch("/api/dxf", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const t = res.headers.get("content-type") || "";
      let msg = "No se pudo generar el plano DXF.";
      if (t.includes("json")) msg = (await res.json()).error || msg;
      throw new Error(msg);
    }
    const blob = await res.blob();
    descargarBlob(blob, `Plano_SPCR_${slugNombre(data.nombre_proyecto)}.dxf`);
    toast("Plano DXF descargado. Ábralo en AutoCAD (unidades: metros).");
  } catch (e) { toast(errorRed(e), true); }
  finally { btn.disabled = false; btn.textContent = "Plano AutoCAD (DXF)"; }
}

async function modeloDxf3d() {
  const data = payload();
  for (const [k, et] of [["nombre_proyecto","el nombre del proyecto"],["nombre_cliente","el cliente"],["direccion","la dirección"],["ciudad","la ciudad"]]) {
    if (!String(data[k] || "").trim()) { toast("Indique " + et + ".", true); form.elements[k]?.focus(); return; }
  }
  const btn = $("#btn-dxf3d");
  if (!btn) return;
  btn.disabled = true; btn.textContent = "Modelando 3D…";
  try {
    const res = await fetch("/api/dxf3d", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const t = res.headers.get("content-type") || "";
      let msg = "No se pudo generar el AutoCAD 3D.";
      if (t.includes("json")) msg = (await res.json()).error || msg;
      throw new Error(msg);
    }
    const blob = await res.blob();
    descargarBlob(blob, `Modelo3D_SPCR_${slugNombre(data.nombre_proyecto)}.dxf`);
    toast("Modelo 3D descargado (R12). Ábralo en AutoCAD 2024. SHADE o Conceptual. Origen = vértice.");
  } catch (e) { toast(errorRed(e), true); }
  finally { btn.disabled = false; btn.textContent = "AutoCAD 3D (esferas)"; }
}

async function modeloIfc() {
  const data = payload();
  for (const [k, et] of [["nombre_proyecto","el nombre del proyecto"],["nombre_cliente","el cliente"],["direccion","la dirección"],["ciudad","la ciudad"]]) {
    if (!String(data[k] || "").trim()) { toast("Indique " + et + ".", true); form.elements[k]?.focus(); return; }
  }
  const btn = $("#btn-ifc");
  if (!btn) return;
  btn.disabled = true; btn.textContent = "Modelando IFC…";
  try {
    const res = await fetch("/api/ifc", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const t = res.headers.get("content-type") || "";
      let msg = "No se pudo generar el modelo IFC.";
      if (t.includes("json")) msg = (await res.json()).error || msg;
      throw new Error(msg);
    }
    const blob = await res.blob();
    descargarBlob(blob, `Modelo_SPCR_${slugNombre(data.nombre_proyecto)}.ifc`);
    toast("Modelo IFC descargado (con esferas rodantes). Ábralo en Revit (Insertar → IFC) o visor BIM.");
  } catch (e) { toast(errorRed(e), true); }
  finally { btn.disabled = false; btn.textContent = "Modelo BIM (IFC)"; }
}

async function guardar() {
  const data = payload();
  if (!exigirProyecto(data)) return;
  const btn = $("#btn-guardar");
  btn.disabled = true; btn.textContent = "Guardando…";
  try {
    const res = await fetch("/api/guardar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    if (!res.ok) {
      const t = res.headers.get("content-type") || "";
      let msg = "No se pudo guardar.";
      if (t.includes("json")) msg = (await res.json()).error || msg;
      throw new Error(msg);
    }
    const blob = await res.blob();
    const fname = `${slugNombre(data.nombre_proyecto)}.spcr`;
    descargarBlob(blob, fname);
    try {
      const pack = JSON.parse(await blob.text());
      if (pack.resultado) {
        lastResult = pack.resultado;
        render(pack.resultado);
      }
      if (pack.memoria_docx_b64) {
        lastDocx = {
          b64: pack.memoria_docx_b64,
          nombre: pack.memoria_docx_nombre || `Memoria_SPCR_${slugNombre(data.nombre_proyecto)}.docx`,
        };
        const b = $("#btn-docx-guardada");
        if (b) b.hidden = false;
        setTimeout(() => {
          descargarBlob(
            b64aBlob(pack.memoria_docx_b64, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
            lastDocx.nombre,
          );
        }, 400);
      }
    } catch (_) { /* el .spcr ya se descargó */ }
    toast("Proyecto guardado: " + fname + " (incluye cálculo y memoria Word).");
    listarRecientes();
  } catch (e) { toast(errorRed(e), true); }
  finally { btn.disabled = false; btn.textContent = "Guardar proyecto"; }
}

function aplicarProyecto(pack) {
  const data = pack.entrada || pack;
  for (const [k, v] of Object.entries(data)) {
    if (k === "linea_energia" || k === "linea_telecom") continue;
    const el = form.elements[k];
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!v;
    else el.value = v == null ? "" : v;
  }
  if (data.linea_energia) {
    form.elements.energia_Lc.value = data.linea_energia.Lc || "";
    if (data.linea_energia.Ci) form.elements.energia_Ci.value = data.linea_energia.Ci;
    if (data.linea_energia.Ct) form.elements.energia_Ct.value = data.linea_energia.Ct;
    if (form.elements.energia_apantallada) form.elements.energia_apantallada.checked = !!data.linea_energia.apantallada;
  }
  if (data.linea_telecom) {
    form.elements.telecom_Lc.value = data.linea_telecom.Lc || "";
    if (data.linea_telecom.Ci) form.elements.telecom_Ci.value = data.linea_telecom.Ci;
    if (data.linea_telecom.Ct) form.elements.telecom_Ct.value = data.linea_telecom.Ct;
    if (form.elements.telecom_apantallada) form.elements.telecom_apantallada.checked = !!data.linea_telecom.apantallada;
  }
  notaTipo();
  mostrarCubierta();
  mostrarModo();
  if (pack.resultado) { lastResult = pack.resultado; render(pack.resultado); }
  if (pack.memoria_docx_b64) {
    lastDocx = {
      b64: pack.memoria_docx_b64,
      nombre: pack.memoria_docx_nombre || `Memoria_SPCR_${slugNombre(pack.nombre_proyecto || data.nombre_proyecto)}.docx`,
    };
    const b = $("#btn-docx-guardada");
    if (b) b.hidden = false;
  } else {
    lastDocx = null;
    const b = $("#btn-docx-guardada");
    if (b) b.hidden = true;
  }
  toast("Proyecto abierto: " + (pack.nombre_proyecto || data.nombre_proyecto || ""));
}

function descargarMemoriaGuardada() {
  if (!lastDocx || !lastDocx.b64) {
    toast("No hay memoria en el archivo abierto. Genere la memoria Word.", true);
    return;
  }
  descargarBlob(
    b64aBlob(lastDocx.b64, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
    lastDocx.nombre || "Memoria_SPCR.docx",
  );
  toast("Memoria descargada: " + lastDocx.nombre);
}

function render(r) {
  $("#empty-state").hidden = true;
  $("#out").hidden = false;
  const s = r.resumen;
  const v = $("#verdict");
  v.className = "verdict " + (s.riesgo_ok ? "ok" : "no");
  v.textContent = s.riesgo_ok
    ? `Riesgo aceptable (R ≤ RT). Nivel adoptado: ${s.lpl_nombre || s.lpl}.`
    : `El riesgo supera RT. Se diseña LPS ${s.lpl}. ${r.advertencia_riesgo || r.riesgo.lpl_motivo || ""}`;
  $("#kpis").innerHTML = [
    ["LPL", s.lpl],
    ["R1", s.R1 != null ? s.R1.toExponential(2) : "—"],
    ["RT1", "1e-5"],
    ["Nd", fmt(s.Nd, 4) + " /año"],
    ["Ng", fmt(s.Ng, 1) + " /km²·año"],
    ["Ad", fmt(s.Ad, 0) + " m²"],
    ["Esfera R", s.radio_esfera ? s.radio_esfera + " m" : "—"],
    ["Malla", s.malla ? s.malla + " m" : "—"],
    ["Cubierta", s.tipo_cubierta_nombre || "—"],
    ["Bajantes", s.bajantes ?? "—"],
    ...(s.n_torres ? [["Torres", s.n_torres]] : []),
    ...(s.cancha_pct != null ? [["Cancha", fmt(s.cancha_pct, 0) + " %"]] : []),
    ...(s.graderias_pct != null ? [["Graderías", fmt(s.graderias_pct, 0) + " %"]] : []),
  ].map(([k, val]) => `<div class="kpi"><span>${k}</span><strong>${val}</strong></div>`).join("");

  const checks = r.riesgo.checks || [];
  $("#tbl-r").innerHTML = `<thead><tr><th>Riesgo</th><th>Valor</th><th>RT</th><th></th></tr></thead><tbody>` +
    checks.filter((c) => c.aplica).map((c) => `<tr>
      <td>${c.id} ${c.titulo}</td>
      <td>${c.valor != null ? Number(c.valor).toExponential(2) : "—"}</td>
      <td>${c.limite != null ? Number(c.limite).toExponential(0) : "—"}</td>
      <td><span class="badge ${c.cumple ? "ok" : "no"}${c.obligatorio ? "" : " ref"}">${c.cumple ? "CUMPLE" : "NO CUMPLE"}</span></td>
    </tr>`).join("") + `</tbody>`;

  const comp = r.riesgo.componentes || {};
  const r1Tot = Number(comp.R1) || 0;
  const compKeys = [
    ["RA", "Rayo en estructura (toque/paso)"],
    ["RB", "Rayo en estructura (incendio)"],
    ["RC", "Rayo en estructura (sobretensión)"],
    ["RM", "Rayo cercano a estructura (LEMP)"],
    ["RU", "Rayo en acometida (toque/paso)"],
    ["RV", "Rayo en acometida (incendio)"],
    ["RW", "Rayo en acometida (sobretensión)"],
    ["RZ", "Rayo cercano a acometida"],
  ];
  $("#risk-bars").innerHTML = compKeys.map(([k, desc]) => {
    const val = Number(comp[k]) || 0;
    const pct = r1Tot > 0 ? Math.min(100, (val / r1Tot) * 100) : 0;
    return `<div class="rbar" title="${desc}">
      <span class="rbar-id">${k}</span>
      <div class="rbar-track"><div class="rbar-fill" style="width:${pct.toFixed(1)}%"></div></div>
      <span class="rbar-val">${pct.toFixed(0)}% · ${val.toExponential(1)}</span>
    </div>`;
  }).join("");

  const lps = r.lps || {};
  const box = $("#lps-txt");
  if (!lps.requerido) {
    box.innerHTML = `<p class="hint">${lps.mensaje || "No se exige LPS formal."}</p>`;
  } else {
    const g = lps.geo;
    const q = lps.cuantificacion || {};
    const cubNom = g.tipo_cubierta_nombre || "Terraza plana";
    const cob = g.cobertura || {};
    const betaTxt = g.tipo_cubierta === "estadio"
      ? ` ${g.torres ? g.torres.length : 0} torres. Cancha ${fmt((cob.cancha || {}).pct, 0)} % · graderías ${fmt((cob.graderias || {}).pct, 0)} % cubiertas por esfera rodante.`
      : (g.tipo_cubierta && g.tipo_cubierta !== "plana"
      ? ` Pendiente ${fmt(g.beta_deg,1)}° (${fmt(g.beta_pct,1)} %). H alero ${fmt(g.H_alero,2)} m · cumbrera ${fmt(g.H_cumbrera,2)} m.`
      : "");
    const ch = g.chequeo_alero || {};
    const aleroTxt = ch.nota ? `<p class="hint">${ch.nota}</p>` : "";
    const nat = g.natural && g.natural.nota ? `<p class="hint">${g.natural.nota}</p>` : "";
    const dsg = g.desglose || {};
    const dsgTxt = g.tipo_cubierta && g.tipo_cubierta !== "plana"
      ? `<p class="hint">Cumbrera ${fmt(dsg.cumbrera_m,1)} m · aleros ${fmt(dsg.aleros_m,1)} m · hastiales ${fmt(dsg.hastiales_m,1)} m · limatesas ${fmt(dsg.limatesas_m,1)} m · malla interior ${fmt(dsg.malla_interior_m,1)} m.</p>`
      : "";
    const tc = lps.tierra_calc || {};
    const retieBadge = tc.cumple_retie === false
      ? `<span class="badge no">RETIE Rg &gt; 10 Ω (${fmt(tc.Rg_orientativa, 1)} Ω)</span>`
      : `<span class="badge ok">RETIE Rg ≤ 10 Ω (${fmt(tc.Rg_orientativa, 1)} Ω)</span>`;
    const ell1Badge = tc.cumple_ell1 === false
      ? `<span class="badge no">re &lt; ℓ1 (faltan ${fmt(tc.delta_ell1, 1)} m)</span>`
      : `<span class="badge ok">re ≥ ℓ1 OK</span>`;
    box.innerHTML = `<p class="nota">${lps.nivel.nombre}. ${lps.metodo.nota}</p>
      <p class="hint">${cubNom}.${betaTxt} Malla ${g.n_x}×${g.n_y} (D ${fmt(g.Dx,2)} × ${fmt(g.Dy,2)} m). ${g.n_puntas} puntas de ${g.h_punta} m en perímetro. ${g.n_bajantes} bajantes. s(aire)=${fmt(lps.separacion.s_aire,2)} m (kc=${fmt(lps.separacion.kc,2)}).</p>
      <p class="hint">${retieBadge} ${ell1Badge}</p>
      ${g.nota_bajantes ? `<p class="hint">${g.nota_bajantes}</p>` : ""}
      ${aleroTxt}${nat}${dsgTxt}
      <p class="hint">Captación ${fmt(q.conductor_cubierta_merma_m,0)} m · anillo ${fmt(q.anillo_m,0)} m · ${q.varillas_und} varillas ${q.varilla_m} m · ${q.calibre_captacion}.</p>`;
    dibujarPlanta(g);
    dibujarAlzado(g);
  }
  $("#pasos").innerHTML = (r.pasos || []).map((p) => `<article class="paso">
    <h4>${p.id}. ${p.titulo}</h4>
    <div class="meta">${p.norma || ""}</div>
    <div class="meta">${p.formula || ""}</div>
    <p>${p.desarrollo || ""}</p>
    <div class="valor">${fmt(p.resultado, 4)} ${p.unidad || ""}</div>
  </article>`).join("");

  const spd = r.spd || {};
  $("#spd-nota").textContent = spd.nota || "";
  $("#tbl-spd").innerHTML = `<thead><tr><th>Ubicación</th><th>Tipo</th><th>Iimp / In</th><th>Up máx</th></tr></thead><tbody>` +
    (spd.items || []).map((it) => `<tr>
      <td>${it.ubicacion}</td>
      <td>${it.tipo}</td>
      <td>${it.Iimp_kA ? it.Iimp_kA + " / " : ""}${it.In_kA} kA</td>
      <td>${Number(it.Up_kV).toFixed(2)} kV</td>
    </tr>`).join("") + `</tbody>`;

  const pres = r.presupuesto || {};
  const mon = pres.moneda || "COP";
  const fmtMoney = (v) => Number(v || 0).toLocaleString("es-CO", { maximumFractionDigits: 0 }) + " " + mon;
  $("#apu-resumen").textContent = `Materiales: ${fmtMoney(pres.subtotal_materiales)} · Mano de obra (${Math.round((pres.mano_obra_pct || 0.3) * 100)}%): ${fmtMoney(pres.mano_obra)} · Total estimado: ${fmtMoney(pres.total)}`;
  $("#tbl-apu").innerHTML = `<thead><tr><th>Ítem</th><th>Und</th><th>Cant.</th><th>P. Unit.</th><th>Subtotal</th></tr></thead><tbody>` +
    (pres.items || []).map((it) => `<tr>
      <td>${it.descripcion}</td>
      <td>${it.unidad}</td>
      <td>${fmt(it.cantidad, 1)}</td>
      <td>${fmtMoney(it.precio_unitario)}</td>
      <td>${fmtMoney(it.subtotal)}</td>
    </tr>`).join("") + `</tbody>`;
}

const COLOR_SEG = {
  malla: "#c4843a",
  alero: "#e0a45c",
  cumbrera: "#f0d090",
  hastial: "#c4843a",
  limatesa: "#d09145",
  hilo: "#7eb0d4",
};

function puntosPerimetro(L, W, spacing) {
  const s = Math.max(Number(spacing) || 20, 0.5);
  const lado = (len) => {
    const n = Math.max(1, Math.ceil(len / s - 1e-12));
    return Array.from({ length: n + 1 }, (_, i) => i * len / n);
  };
  const xs = lado(L), ys = lado(W);
  const pts = [];
  for (const x of xs) pts.push({ x, y: 0 });
  for (const y of ys.slice(1)) pts.push({ x: L, y });
  for (const x of xs.slice(0, -1).reverse()) pts.push({ x, y: W });
  for (const y of ys.slice(1, -1).reverse()) pts.push({ x: 0, y });
  return pts;
}

function dibujarPlanta(g) {
  const c = $("#croquis"); if (!c) return;
  const ctx = c.getContext("2d");
  const W = c.width, H = c.height;
  ctx.fillStyle = "#10181f"; ctx.fillRect(0, 0, W, H);
  const pad = 48;
  const s = Math.min((W - 2 * pad) / g.L, (H - 2 * pad) / g.W);
  const ox = (W - g.L * s) / 2, oy = (H - g.W * s) / 2 + 8;
  const X = (x) => ox + x * s, Y = (y) => oy + (g.W - y) * s;
  const st = g.estadio || {};
  if (st.field) {
    const rec = st.recinto || { x0: 0, y0: 0, x1: g.L, y1: g.W };
    ctx.strokeStyle = "#8b9bab"; ctx.lineWidth = 1.4;
    ctx.strokeRect(X(rec.x0), Y(rec.y1), (rec.x1 - rec.x0) * s, (rec.y1 - rec.y0) * s);
    const f = st.field;
    ctx.fillStyle = "rgba(61,186,139,0.18)";
    ctx.fillRect(X(f.x0), Y(f.y1), (f.x1 - f.x0) * s, (f.y1 - f.y0) * s);
    ctx.strokeStyle = "#3dba8b"; ctx.lineWidth = 1.6;
    ctx.strokeRect(X(f.x0), Y(f.y1), (f.x1 - f.x0) * s, (f.y1 - f.y0) * s);
  }
  const lineas = g.planta_lineas || [];
  if (lineas.length) {
    ctx.lineWidth = 1.7;
    for (const ln of lineas) {
      ctx.strokeStyle = COLOR_SEG[ln.k] || "#c4843a";
      ctx.lineWidth = ln.k === "cumbrera" || ln.k === "limatesa" ? 2.4 : 1.6;
      ctx.beginPath();
      ctx.moveTo(X(ln.x1), Y(ln.y1));
      ctx.lineTo(X(ln.x2), Y(ln.y2));
      ctx.stroke();
    }
  } else {
    ctx.strokeStyle = "#c4843a"; ctx.lineWidth = 1.7;
    for (let i = 0; i < g.n_x; i++) {
      const x = g.n_x === 1 ? 0 : i * g.L / (g.n_x - 1);
      ctx.beginPath(); ctx.moveTo(X(x), Y(0)); ctx.lineTo(X(x), Y(g.W)); ctx.stroke();
    }
    for (let j = 0; j < g.n_y; j++) {
      const y = g.n_y === 1 ? 0 : j * g.W / (g.n_y - 1);
      ctx.beginPath(); ctx.moveTo(X(0), Y(y)); ctx.lineTo(X(g.L), Y(y)); ctx.stroke();
    }
  }
  const baj = Array.isArray(g.bajantes_xy) && g.bajantes_xy.length
    ? g.bajantes_xy
    : puntosPerimetro(g.L, g.W, g.espaciamiento_bajantes_m || 20);
  ctx.fillStyle = "#3dba8b";
  for (const p of baj) ctx.fillRect(X(p.x) - 4, Y(p.y) - 4, 8, 8);
  const pun = Array.isArray(g.puntas_xy) && g.puntas_xy.length ? g.puntas_xy : [];
  ctx.fillStyle = "#e6c35c";
  for (const p of pun) {
    ctx.beginPath();
    ctx.moveTo(X(p.x), Y(p.y) - 7);
    ctx.lineTo(X(p.x) + 5, Y(p.y) + 4);
    ctx.lineTo(X(p.x) - 5, Y(p.y) + 4);
    ctx.closePath();
    ctx.fill();
  }
  const R = g.radio_esfera || 45;
  for (const t of g.torres || []) {
    ctx.fillStyle = "#e0a45c";
    ctx.beginPath();
    ctx.arc(X(t.x), Y(t.y), 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "rgba(126,176,212,0.7)";
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 1.2;
    const r = Math.min(R, Math.sqrt(Math.max((t.z_punta || t.h || 40) * (2 * R - (t.z_punta || t.h || 40)), 0)));
    ctx.beginPath();
    ctx.arc(X(t.x), Y(t.y), r * s, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "#e8eef2";
    ctx.font = "11px IBM Plex Sans";
    ctx.fillText(t.tag || "T", X(t.x) + 8, Y(t.y) - 8);
  }
  ctx.fillStyle = "#8b9bab"; ctx.font = "12px IBM Plex Sans";
  const cub = g.tipo_cubierta_nombre ? `  ${g.tipo_cubierta_nombre}` : "";
  ctx.fillText(`${g.L.toFixed(1)} × ${g.W.toFixed(1)} m   malla ${g.w_malla} m   ${g.n_puntas} puntas   ${g.n_bajantes} bajantes${cub}`, 14, 20);
}

function dibujarAlzado(g) {
  const c = $("#alzado"); if (!c) return;
  const ctx = c.getContext("2d");
  const W = c.width, Hh = c.height;
  ctx.fillStyle = "#10181f"; ctx.fillRect(0, 0, W, Hh);
  const R = g.radio_esfera || 30;
  const perfil = (g.perfil && g.perfil.length >= 2) ? g.perfil : [[0, g.H_alero || g.H], [g.W || g.L, g.H_cumbrera || g.H]];
  const span = Math.max(g.W, g.L, perfil[perfil.length - 1][0] || 1);
  const zMax = Math.max(g.H_max || g.H, ...perfil.map((p) => p[1]), 1);
  const Htot = zMax + Math.min(R * 0.45, 25);
  const pad = 40;
  const s = Math.min((W - 2 * pad) / span, (Hh - 2 * pad) / Htot);
  const ox = (W - span * s) / 2;
  const X = (x) => ox + x * s;
  const Z = (z) => Hh - pad - z * s;
  const Ha = g.H_alero || perfil[0][1];
  ctx.fillStyle = "#1e3a4f";
  ctx.strokeStyle = "#7eb0d4";
  ctx.beginPath();
  ctx.moveTo(X(0), Z(0));
  ctx.lineTo(X(0), Z(Ha));
  for (const p of perfil) ctx.lineTo(X(p[0]), Z(p[1]));
  ctx.lineTo(X(span), Z(0));
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.strokeStyle = "#c4843a";
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(X(perfil[0][0]), Z(perfil[0][1]));
  for (let i = 1; i < perfil.length; i++) ctx.lineTo(X(perfil[i][0]), Z(perfil[i][1]));
  ctx.stroke();
  const hp = g.h_punta || 1;
  const picos = perfil.filter((p, i, arr) => {
    if (arr.length === 1) return true;
    const z = p[1];
    const prev = i ? arr[i - 1][1] : z;
    const next = i < arr.length - 1 ? arr[i + 1][1] : z;
    return z >= prev && z >= next && z >= (g.H_alero || 0) - 1e-6;
  });
  if (!picos.length) picos.push(perfil[0], perfil[perfil.length - 1]);
  ctx.lineWidth = 2;
  for (const p of picos) {
    ctx.beginPath();
    ctx.moveTo(X(p[0]), Z(p[1]));
    ctx.lineTo(X(p[0]), Z(p[1] + hp));
    ctx.stroke();
    ctx.fillStyle = "#f0d090";
    ctx.beginPath();
    ctx.arc(X(p[0]), Z(p[1] + hp), 3.5, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.strokeStyle = "#7eb0d4"; ctx.setLineDash([6, 4]); ctx.lineWidth = 1.4;
  const cx = perfil.reduce((s, p) => s + p[0], 0) / perfil.length;
  const cz = Math.max(...perfil.map((p) => p[1]));
  ctx.beginPath();
  ctx.arc(X(cx), Z(cz + R), R * s, 0, Math.PI * 2);
  ctx.stroke();
  ctx.setLineDash([]);
  for (const t of g.torres || []) {
    const sT = (g.pendiente_eje || "L") === "L" ? t.y : t.x;
    const zt = t.z_punta || t.h || zMax;
    ctx.strokeStyle = "#e0a45c";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(X(sT), Z(0));
    ctx.lineTo(X(sT), Z(zt));
    ctx.stroke();
    ctx.fillStyle = "#f0d090";
    ctx.beginPath();
    ctx.arc(X(sT), Z(zt), 4, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = "#8b9bab"; ctx.font = "12px IBM Plex Sans";
  const cub = g.tipo_cubierta_nombre || "Terraza";
  ctx.fillText(`Alzado  ${cub}  H alero=${fmt(Ha, 1)} m  H máx=${fmt(zMax, 1)} m   esfera R=${R} m`, 14, 20);
}

async function listarRecientes() {
  const wrap = $("#wrap-recientes"), sel = $("#proyectos-recientes");
  if (!wrap || !sel) return;
  try {
    const js = await (await fetch("/api/proyectos")).json();
    const items = js.proyectos || [];
    sel.innerHTML = `<option value="">Abrir uno reciente…</option>` +
      items.map((p) => `<option value="${p.archivo}">${p.nombre_proyecto} (${p.mtime})</option>`).join("");
    wrap.hidden = items.length === 0;
  } catch { wrap.hidden = true; }
}

$("#btn-calcular").onclick = analizar;
$("#btn-word").onclick = memoria;
if ($("#btn-dxf")) $("#btn-dxf").onclick = planoDxf;
if ($("#btn-dxf3d")) $("#btn-dxf3d").onclick = modeloDxf3d;
if ($("#btn-ifc")) $("#btn-ifc").onclick = modeloIfc;
$("#btn-guardar").onclick = guardar;
$("#btn-ejemplo").onclick = cargarEjemplo;
function cerrarDlgAbrir() {
  const dlg = $("#dlg-abrir");
  if (dlg) dlg.hidden = true;
}
async function abrirGuardado(archivo) {
  const texto = await (await fetch("/api/proyectos/" + encodeURIComponent(archivo))).text();
  aplicarProyecto(JSON.parse(texto));
  cerrarDlgAbrir();
}
async function abrirProyecto() {
  const dlg = $("#dlg-abrir");
  const lista = $("#lista-proyectos");
  const vacio = $("#dlg-abrir-vacio");
  if (!dlg || !lista) {
    $("#file-proyecto").click();
    return;
  }
  lista.innerHTML = "";
  if (vacio) vacio.hidden = true;
  dlg.hidden = false;
  try {
    const js = await (await fetch("/api/proyectos")).json();
    const items = js.proyectos || [];
    if (!items.length) {
      if (vacio) vacio.hidden = false;
      return;
    }
    lista.innerHTML = items.map((p) =>
      `<li><button type="button" data-archivo="${p.archivo}"><span>${p.nombre_proyecto}</span><span class="meta">${p.mtime}</span></button></li>`
    ).join("");
    lista.querySelectorAll("button").forEach((btn) => {
      btn.onclick = async () => {
        try { await abrirGuardado(btn.dataset.archivo); }
        catch (e) { toast(errorRed(e), true); }
      };
    });
  } catch {
    if (vacio) {
      vacio.hidden = false;
      vacio.textContent = "No se pudo leer la carpeta de proyectos. Use Examinar…";
    }
  }
}
$("#btn-abrir").onclick = abrirProyecto;
const btnExaminar = $("#btn-examinar");
if (btnExaminar) btnExaminar.onclick = () => { cerrarDlgAbrir(); $("#file-proyecto").click(); };
const btnCerrarAbrir = $("#btn-cerrar-abrir");
if (btnCerrarAbrir) btnCerrarAbrir.onclick = cerrarDlgAbrir;
const dlgAbrir = $("#dlg-abrir");
if (dlgAbrir) dlgAbrir.addEventListener("click", (e) => { if (e.target === dlgAbrir) cerrarDlgAbrir(); });
const btnDocx = $("#btn-docx-guardada");
if (btnDocx) btnDocx.onclick = descargarMemoriaGuardada;
$("#tipo_construccion").onchange = notaTipo;
$("#ciudad_ng").onchange = aplicarCiudad;
if ($("#modo_geometria")) $("#modo_geometria").onchange = mostrarModo;
if ($("#btn-fifa")) $("#btn-fifa").onclick = plantillaFifa;
if ($("#tipo_cubierta")) $("#tipo_cubierta").onchange = mostrarCubierta;
if ($("#pendiente_modo")) $("#pendiente_modo").onchange = mostrarCubierta;
if ($("#material_cubierta")) $("#material_cubierta").onchange = mostrarCubierta;
if ($("#asimetrico")) $("#asimetrico").onchange = mostrarCubierta;
mostrarCubierta();
mostrarModo();
$("#file-proyecto").onchange = async () => {
  const f = $("#file-proyecto").files[0];
  $("#file-proyecto").value = "";
  if (!f) return;
  try { aplicarProyecto(JSON.parse(await f.text())); }
  catch (e) { toast(errorRed(e), true); }
};
$("#proyectos-recientes").onchange = async () => {
  const a = $("#proyectos-recientes").value;
  if (!a) return;
  try {
    const texto = await (await fetch("/api/proyectos/" + encodeURIComponent(a))).text();
    aplicarProyecto(JSON.parse(texto));
    $("#proyectos-recientes").value = "";
  } catch (e) { toast(errorRed(e), true); }
};
notaTipo();
listarRecientes();

async function presupuestoExcel() {
  const data = payload();
  if (!exigirProyecto(data)) return;
  toast("Generando presupuesto Excel…");
  const resp = await fetch("/api/excel", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!resp.ok) {
    const js = await resp.json().catch(() => ({ error: "Error HTTP " + resp.status }));
    toast(js.error || "Error", true);
    return;
  }
  const blob = await resp.blob();
  descargarBlob(blob, `Presupuesto_SPCR_${slugNombre(data.nombre_proyecto)}.xlsx`);
  toast("Presupuesto Excel (.xlsx) descargado.");
}
const btnExcel = $("#btn-excel");
if (btnExcel) btnExcel.onclick = () => presupuestoExcel().catch((e) => toast(errorRed(e), true));

function buildBufferGeometry(faces, cx, cy) {
  const pos = [];
  for (const f of faces || []) {
    if (!f || f.length < 3) continue;
    const mapPt = (p) => [p[0] - cx, p[2], -(p[1] - cy)];
    const p0 = mapPt(f[0]);
    for (let i = 1; i + 1 < f.length; i++) {
      const p1 = mapPt(f[i]);
      const p2 = mapPt(f[i + 1]);
      pos.push(...p0, ...p1, ...p2);
    }
  }
  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  geom.computeVertexNormals();
  return geom;
}

function buildLineSegments(segs, cx, cy, colorHex) {
  const pos = [];
  for (const s of segs || []) {
    if (!s || s.length < 2) continue;
    pos.push(s[0][0] - cx, s[0][2], -(s[0][1] - cy), s[1][0] - cx, s[1][2], -(s[1][1] - cy));
  }
  const geom = new THREE.BufferGeometry();
  geom.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  return new THREE.LineSegments(geom, new THREE.LineBasicMaterial({ color: colorHex }));
}

let viewer3dCleanup = null;
async function cargarVista3D() {
  if (typeof THREE === "undefined") {
    toast("Three.js no pudo cargarse (requiere conexión a internet).", true);
    return;
  }
  const box = $("#viewer3d");
  box.hidden = false;
  toast("Calculando geometría 3D…");
  const resp = await fetch("/api/modelo3d", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload()),
  });
  const js = await resp.json();
  if (!js.ok) { toast(js.error || "Error 3D", true); return; }
  const m = js.modelo;
  if (viewer3dCleanup) { viewer3dCleanup(); viewer3dCleanup = null; }
  box.innerHTML = "";
  const w = box.clientWidth || 560;
  const h = box.clientHeight || 340;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0c1319);
  const camera = new THREE.PerspectiveCamera(45, w / h, 0.5, 2000);
  const maxD = Math.max(m.L || 20, m.W || 20, m.H_max || 10);
  camera.position.set(maxD * 1.1, maxD * 0.85, maxD * 1.1);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(w, h);
  box.appendChild(renderer.domElement);
  const controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  scene.add(new THREE.AmbientLight(0xffffff, 0.65));
  const dir = new THREE.DirectionalLight(0xffffff, 0.75);
  dir.position.set(maxD, maxD * 1.5, maxD * 0.8);
  scene.add(dir);

  const cx = (m.L || 0) / 2;
  const cy = (m.W || 0) / 2;
  scene.add(new THREE.GridHelper(maxD * 2.5, 20, 0x2a3a46, 0x1a2630));
  if (m.protegidas?.length) {
    scene.add(new THREE.Mesh(
      buildBufferGeometry(m.protegidas, cx, cy),
      new THREE.MeshPhongMaterial({ color: 0x3dba8b, transparent: true, opacity: 0.25, side: THREE.DoubleSide })
    ));
  }
  if (m.expuestas?.length) {
    scene.add(new THREE.Mesh(
      buildBufferGeometry(m.expuestas, cx, cy),
      new THREE.MeshPhongMaterial({ color: 0xe85d4c, transparent: true, opacity: 0.55, side: THREE.DoubleSide })
    ));
  }
  if (m.esferas?.length) {
    scene.add(new THREE.Mesh(
      buildBufferGeometry(m.esferas, cx, cy),
      new THREE.MeshPhongMaterial({ color: 0x4ca6ff, transparent: true, opacity: 0.14, wireframe: true })
    ));
  }
  scene.add(buildLineSegments(m.aristas, cx, cy, 0x8ea3b5));
  scene.add(buildLineSegments(m.malla, cx, cy, 0xe0a45c));
  scene.add(buildLineSegments(m.puntas, cx, cy, 0xffffff));

  let rafId = 0;
  function animate() {
    rafId = requestAnimationFrame(animate);
    controls.update();
    renderer.render(scene, camera);
  }
  animate();
  viewer3dCleanup = () => {
    cancelAnimationFrame(rafId);
    renderer.dispose();
  };
  toast("Vista 3D lista.");
}
const btnVer3d = $("#btn-ver-3d");
if (btnVer3d) btnVer3d.onclick = () => cargarVista3D().catch((e) => toast(errorRed(e), true));

let perfilLogoB64 = "";
async function cargarPerfilInicial() {
  try {
    const js = await (await fetch("/api/perfil")).json();
    if (!js.ok || !js.perfil) return;
    const p = js.perfil;
    perfilLogoB64 = p.logo_b64 || "";
    if (!form.elements.empresa_diseno?.value && p.empresa_diseno) form.elements.empresa_diseno.value = p.empresa_diseno;
    if (!form.elements.ingeniero?.value && p.ingeniero) form.elements.ingeniero.value = p.ingeniero;
    if (!form.elements.matricula_profesional?.value && p.matricula_profesional) form.elements.matricula_profesional.value = p.matricula_profesional;
    if ($("#pf-empresa")) $("#pf-empresa").value = p.empresa_diseno || "";
    if ($("#pf-ingeniero")) $("#pf-ingeniero").value = p.ingeniero || "";
    if ($("#pf-mp")) $("#pf-mp").value = p.matricula_profesional || "";
    if ($("#pf-moneda")) $("#pf-moneda").value = p.moneda || "COP";
    if ($("#pf-logo-prev")) $("#pf-logo-prev").textContent = perfilLogoB64 ? "Logo guardado actualmente." : "Sin logo guardado.";
  } catch { /* ignore */ }
}
cargarPerfilInicial();

const dlgPerfil = $("#dlg-perfil");
if ($("#btn-perfil")) $("#btn-perfil").onclick = () => { if (dlgPerfil) dlgPerfil.hidden = false; };
if ($("#btn-cerrar-perfil")) $("#btn-cerrar-perfil").onclick = () => { if (dlgPerfil) dlgPerfil.hidden = true; };
if ($("#pf-logo")) {
  $("#pf-logo").onchange = () => {
    const f = $("#pf-logo").files[0];
    if (!f) return;
    const reader = new FileReader();
    reader.onload = () => {
      perfilLogoB64 = String(reader.result || "");
      if ($("#pf-logo-prev")) $("#pf-logo-prev").textContent = `Logo listo (${f.name}).`;
    };
    reader.readAsDataURL(f);
  };
}
if ($("#btn-guardar-perfil")) {
  $("#btn-guardar-perfil").onclick = async () => {
    try {
      const body = {
        empresa_diseno: $("#pf-empresa")?.value || "",
        ingeniero: $("#pf-ingeniero")?.value || "",
        matricula_profesional: $("#pf-mp")?.value || "",
        moneda: $("#pf-moneda")?.value || "COP",
        logo_b64: perfilLogoB64,
      };
      const resp = await fetch("/api/perfil", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const js = await resp.json();
      if (!js.ok) { toast(js.error || "Error al guardar perfil", true); return; }
      if (form.elements.empresa_diseno) form.elements.empresa_diseno.value = body.empresa_diseno;
      if (form.elements.ingeniero) form.elements.ingeniero.value = body.ingeniero;
      if (form.elements.matricula_profesional) form.elements.matricula_profesional.value = body.matricula_profesional;
      if (dlgPerfil) dlgPerfil.hidden = true;
      toast("Perfil de firma / marca blanca guardado.");
    } catch (e) { toast(errorRed(e), true); }
  };
}
