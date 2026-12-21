// MusicPower dashboard card. All actions go through Home Assistant.
(() => {
  if (customElements.get("musicpower-card")) return;

  const modes = ["Auto", "AirPlay", "USB DAC", "R-Music"];
  const isPlayer = s => s?.entity_id.startsWith("media_player.") && s.attributes.musicpower === true;
  const players = hass => Object.values(hass?.states || {}).filter(isPlayer);
  const label = s => s.attributes.friendly_name || s.entity_id;
  const chinese = hass => (hass?.language || navigator.language).startsWith("zh");
  const online = s => s && !["unknown", "unavailable"].includes(s.state);
  const template = document.createElement("template");
  template.innerHTML = `
    <style>
      :host{display:block;--ink:var(--primary-text-color,#15273a);--muted:var(--secondary-text-color,#627286);
        --accent:var(--primary-color,#087f87);--tint:color-mix(in srgb,var(--accent) 12%,transparent)}
      *{box-sizing:border-box} [hidden]{display:none!important}
      ha-card{container-type:inline-size;display:block;overflow:hidden;color:var(--ink);
        background:var(--card-background-color,#fff);border-radius:var(--ha-card-border-radius,21px)}
      header,.row,footer,nav,.readout{display:flex;align-items:center;gap:9px}
      header{flex-wrap:wrap;background:radial-gradient(ellipse at 96% -40%,#26899f,transparent 80%),
        linear-gradient(120deg,#10273e,#114859);color:#fff;padding:19px 20px 15px;gap:12px}
      header.quiet{background:linear-gradient(115deg,#17273a,#3b5063)}
      .brand{width:43px;height:43px;flex:none;border-radius:13px;background:#ffffff14;padding:8px}
      .info{flex:1;min-width:0}.info b,small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      .info b{font-size:17px;line-height:1.4}small{font-size:12px;color:#d1e2ee;line-height:1.6}
      .readout{width:100%;align-items:baseline;gap:6px;font-variant-numeric:tabular-nums}
      strong{font-size:35px;font-weight:550;line-height:1.18;letter-spacing:-1px}
      .secondary{margin-left:auto;font-size:13px;color:#abebde}
      button{cursor:pointer;border:0;border-radius:11px;background:none;font:inherit;color:inherit;
        display:inline-flex;align-items:center;justify-content:center;gap:5px;min-height:38px;min-width:38px;padding:0}
      button:disabled,input:disabled{opacity:.42;cursor:default}
      button:hover:enabled,button[aria-pressed=true]{color:var(--accent);background:var(--tint)}
      header button,header button:hover:enabled{color:white;background:#ffffff20;border-radius:50%}
      button:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
      ha-icon{--mdc-icon-size:21px;pointer-events:none}
      .row{margin:8px 12px;gap:4px}
      input{min-width:0;flex:1;cursor:pointer;height:38px;accent-color:var(--accent);margin:0 5px}
      nav{padding:0 14px 12px;gap:2px}
      nav button{flex:1;font-size:12px;white-space:nowrap;font-weight:550}
      footer{border-top:1px solid var(--divider-color,#8195a029);padding:7px 13px;gap:5px}
      footer button{font-size:12px;padding:0 9px;--mdc-icon-size:18px}
      #more{margin-left:auto}#error{font-size:13px;color:var(--error-color,#ad3925);margin:0 16px 12px}
      @container (max-width:310px){header{padding:14px;gap:8px}.brand{display:none}nav{display:grid;
        grid-template-columns:1fr 1fr}.row{margin:6px}footer{padding:6px}.secondary{font-size:12px}}
    </style>
    <ha-card>
      <header>
        <svg class="brand" viewBox="0 0 32 32" fill="none" stroke="#68e9cf" stroke-width="3.6" stroke-linecap="round" aria-hidden="true">
          <path d="M4 13v6m6-11v16m6-21v26m6-21v16"/><path d="M28 13v6" stroke="#ffbd66"/>
        </svg>
        <div class="info"><b id="name"></b><small id="status"></small></div>
        <button id="power"><ha-icon icon="mdi:power"></ha-icon></button>
        <div class="readout"><strong id="value"></strong><span id="unit"></span><span class="secondary" id="other"></span></div>
      </header>
      <div class="row">
        <button id="mute"><ha-icon icon="mdi:volume-high"></ha-icon></button>
        <button id="down"><ha-icon icon="mdi:minus"></ha-icon></button>
        <input id="level" type="range" min="0" step="1" max="60">
        <button id="up"><ha-icon icon="mdi:plus"></ha-icon></button>
      </div>
      <nav><button>Auto</button><button>AirPlay</button><button>USB DAC</button><button>R-Music</button></nav>
      <footer>
        <button id="oled"><ha-icon icon="mdi:monitor"></ha-icon><span></span></button>
        <button id="led"><ha-icon icon="mdi:lightbulb-outline"></ha-icon><span></span></button>
        <button id="more"><ha-icon icon="mdi:dots-horizontal"></ha-icon></button>
      </footer>
      <div id="error" role="alert" hidden></div>
    </ha-card>`;

  class MusicPowerCard extends HTMLElement {
    static getConfigElement() { return document.createElement("musicpower-card-editor"); }
    static getStubConfig(hass) { return {entity: players(hass)[0]?.entity_id || ""}; }
    getCardSize() { return 6; }
    getGridOptions() { return {columns: 12, rows: "auto", min_columns: 6}; }

    constructor() {
      super();
      this.attachShadow({mode: "open"}).append(template.content.cloneNode(true));
      this.ui = Object.fromEntries([...this.shadowRoot.querySelectorAll("[id]")].map(el => [el.id, el]));
      this.sources = [...this.shadowRoot.querySelectorAll("nav button")];
      const ui = this.ui;
      this.sources.forEach((b, i) => b.onclick = () => this.send("select_source", {source: modes[i]}));
      ui.power.onclick = () => this.send(this.player.state === "off" ? "turn_on" : "turn_off");
      ui.mute.onclick = () => this.send("volume_mute", {is_volume_muted: !this.player.attributes.is_volume_muted});
      ui.down.onclick = () => this.send("volume_down");
      ui.up.onclick = () => this.send("volume_up");
      ui.level.oninput = () => {
        this.dragging = true;
        this.readout(Number(ui.level.value));
      };
      ui.level.onchange = () => {
        this.dragging = false;
        this.send("volume_set", {volume_level: Number(ui.level.value) / 60});
      };
      ui.level.onpointercancel = ui.level.onblur = () => {
        if (this.dragging) { this.dragging = false; this.paint(); }
      };
      for (const key of ["led", "oled"]) {
        ui[key].onclick = () => {
          const light = this.lights[key];
          if (online(light)) this.send(light.state === "on" ? "turn_off" : "turn_on", {}, light.entity_id);
        };
      }
      ui.more.onclick = () => this.dispatchEvent(new CustomEvent("hass-more-info", {
        detail: {entityId: this.entity}, bubbles: true, composed: true,
      }));
    }

    setConfig(config) {
      if (config.entity && !config.entity.startsWith("media_player.")) throw Error("Select a MusicPower media player");
      this.entity = config.entity;
      this.lightIds = null;
      this.registry = null;
      this.dragging = false;
      this.ui.error.hidden = true;
      if (this.h) this.hass = this.h;
    }

    set hass(h) {
      this.h = h;
      const p = h.states[this.entity];
      // Resolve only sibling MusicPower lights. Entity names can be changed freely.
      if (!this.lightIds || this.registry !== h.entities || this.lastId !== this.entity) {
        this.registry = h.entities;
        this.lastId = this.entity;
        const id = h.entities?.[this.entity]?.device_id;
        this.lightIds = id ? Object.keys(h.entities).filter(key => key.startsWith("light.") &&
          h.entities[key].device_id === id && h.entities[key].platform === "musicpower") : [];
      }
      const lights = {};
      for (const key of this.lightIds) {
        const state = h.states[key];
        const colors = state?.attributes.supported_color_modes || [];
        if (colors.includes("rgb")) lights.led = state;
        if (colors.includes("onoff")) lights.oled = state;
      }
      const zh = chinese(h);
      if (this.lights && this.renderedEntity === this.entity && this.player === p && this.zh === zh &&
          this.lights.led === lights.led && this.lights.oled === lights.oled) return;
      this.zh = zh;
      this.renderedEntity = this.entity;
      this.player = p;
      this.lights = lights;
      this.paint();
    }

    async send(service, args = {}, entity = this.entity) {
      if (!this.available || this.sending) return;
      this.sending = true;
      this.ui.error.hidden = true;
      this.paint();
      try {
        await this.h.callService(entity.split(".")[0], service, {entity_id: entity, ...args});
      } catch {
        this.ui.error.textContent = this.zh ? "操作失败，请检查设备连接和输入设置。" : "Command failed. Check the connection and input settings.";
        this.ui.error.hidden = false;
      } finally {
        this.sending = false;
        this.paint();
      }
    }

    readout(step) {
      const {value, unit, other} = this.ui;
      const a = this.player?.attributes || {};
      const suffix = this.zh ? "档" : "step";
      const db = a.gain_db;
      const current = step === a.step_index;
      const muted = this.zh ? "静音" : "Muted";
      const gain = step === 0 ? muted : current && Number.isFinite(db) ? db.toFixed(1) : "";
      const showGain = !!gain && a.volume_display === "db";
      value.textContent = !this.available ? "—" : showGain ? gain : step;
      unit.textContent = !this.available ? "" : showGain ? (step ? "dB" : "") : suffix;
      const second = showGain ? step + " " + suffix : gain + (step && gain ? " dB" : "");
      other.textContent = !this.available ? "" : [a.is_volume_muted && step ? muted : "", second].filter(Boolean).join(" · ");
    }

    paint() {
      const {player: p, ui, zh} = this;
      const a = p?.attributes || {};
      const text = (cn, en) => zh ? cn : en;
      const hint = (el, name) => {
        el.title = name;
        el.setAttribute("aria-label", name);
      };
      this.available = !!(isPlayer(p) && online(p));
      const off = p?.state === "off";
      const disabled = !this.available || this.sending || off;
      const playing = p?.state === "playing";
      const rate = a.sample_rate && playing ? (a.sample_rate / 1000) + " kHz" : "";
      ui.name.textContent = isPlayer(p) ? label(p) : "MusicPower";
      ui.status.textContent = !this.entity ? text("请选择功放", "Choose an amplifier")
        : !this.available ? text("设备离线", "Unavailable")
        : off ? text("待机", "Standby")
        : a.auto_standby ? text("自动待机", "Auto standby")
        : [playing ? text("播放中", "Playing") : text("空闲", "Idle"), a.active_input, rate].filter(Boolean).join(" · ");
      this.shadowRoot.querySelector("header").classList.toggle("quiet", !this.available || off || !!a.auto_standby);
      hint(ui.power, off ? text("唤醒", "Wake") : text("待机", "Standby"));
      ui.power.disabled = !this.available || !!this.sending;
      hint(ui.mute, a.is_volume_muted ? text("取消静音", "Unmute") : text("静音", "Mute"));
      ui.mute.firstElementChild.setAttribute("icon", a.is_volume_muted || !a.step_index ? "mdi:volume-off" : "mdi:volume-high");
      ui.mute.setAttribute("aria-pressed", String(!!a.is_volume_muted));
      ui.mute.disabled = disabled;
      const limit = a.volume_limit ?? 60;
      hint(ui.down, text("降低一档", "Volume down"));
      hint(ui.up, text("提高一档", "Volume up"));
      hint(ui.level, text("音量，上限 " + limit + " 档", "Volume, limit " + limit));
      ui.down.disabled = disabled || !a.step_index;
      ui.up.disabled = disabled || a.step_index >= limit;
      ui.level.disabled = disabled || !limit;
      ui.level.max = limit;
      if (!this.dragging && !this.sending) ui.level.value = a.step_index ?? 0;
      this.readout(this.dragging || this.sending ? Number(ui.level.value) : a.step_index);
      this.sources[0].textContent = text("自动", "Auto");
      this.sources.forEach((el, i) => {
        el.disabled = disabled;
        el.setAttribute("aria-pressed", String(a.input_mode === modes[i]));
      });
      for (const key of ["oled", "led"]) {
        const light = this.lights[key];
        const name = key === "oled" ? text("屏幕", "OLED") : text("提示灯", "LED");
        ui[key].hidden = !light;
        ui[key].disabled = !this.available || this.sending || !online(light);
        ui[key].setAttribute("aria-pressed", String(light?.state === "on"));
        ui[key].lastElementChild.textContent = name;
        hint(ui[key], name + text(" · 临时控制", " · Timed override"));
      }
      hint(ui.more, text("设备详情", "More info"));
      ui.more.disabled = !p;
    }
  }

  class Editor extends HTMLElement {
    constructor() {
      super();
      const root = this.attachShadow({mode: "open"});
      root.innerHTML = '<label>MusicPower <select style="width:100%;font:inherit;padding:12px;margin:8px 0;border-radius:10px;background:var(--card-background-color);color:var(--primary-text-color)"></select></label>';
      this.select = root.querySelector("select");
      this.select.onchange = () => {
        this.config = {...this.config, entity: this.select.value};
        this.dispatchEvent(new CustomEvent("config-changed", {
          detail: {config: this.config}, bubbles: true, composed: true,
        }));
      };
    }
    setConfig(c) { this.config = c; this.render(); }
    set hass(h) { this.h = h; this.render(); }
    render() {
      if (!this.h || !this.config) return;
      const options = players(this.h).map(s => [label(s), s.entity_id]);
      const selected = this.config.entity || "";
      if (!options.some(([, id]) => id === selected))
        options.unshift([selected || (chinese(this.h) ? "请选择功放" : "Choose an amplifier"), selected]);
      const key = JSON.stringify([options, selected]);
      if (this.key === key) return;
      this.key = key;
      this.select.replaceChildren(...options.map(([name, id]) => new Option(name, id)));
      this.select.value = selected;
    }
  }

  customElements.define("musicpower-card-editor", Editor);
  customElements.define("musicpower-card", MusicPowerCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "musicpower-card", name: "MusicPower", preview: true,
    description: "桌面功放 · 音量、输入与灯光 / Amplifier controls",
  });
})();
