/** @odoo-module **/

import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import { escape } from "@web/core/utils/strings";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_service";
import { Component, onMounted, onWillStart, onWillUnmount, useRef, useState } from "@odoo/owl";

const DEFAULT_CENTER = { lat: 23.8103, lng: 90.4125 };
const DEFAULT_ZOOM = 6;

/**
 * Generic map client action (Odoo 18+).
 *
 * Context inputs (via action.context):
 * - map_title: string (optional)
 * - map_model: string (required) model to call
 * - map_method: string (required) method returning points
 * - map_kwargs: object (optional) kwargs passed to method
 * - map_company_id: number (optional) company for map provider / API key
 *
 * Point shape:
 *  {lat: Number, lon: Number, title: String, subtitle: String, record_id: Number}
 */
export class MapClientAction extends Component {
    static template = "bquick_geolocation.MapClientAction";
    static props = { ...standardActionServiceProps };

    setup() {
        this.orm = useService("orm");
        this.mapContainer = useRef("mapContainer");
        this._leafletMap = null;
        this._leafletMarkersLayer = null;
        this._googleMap = null;
        this._googleMarkers = [];
        this._googleInfoWindow = null;
        this.mapConfig = {
            provider: "leaflet_osm",
            google_maps_api_key: false,
        };

        this.state = useState({
            title: _t("Map"),
            subtitle: "",
            mapWarning: "",
            loading: false,
            count: 0,
            points: [],
        });

        onWillStart(async () => {
            const ctx = (this.props.action && this.props.action.context) || {};
            const model = ctx.map_model;
            const method = ctx.map_method;
            const kwargs = ctx.map_kwargs || {};
            const companyId = ctx.map_company_id || false;

            this.state.title = ctx.map_title || _t("Map");
            this.state.subtitle = this._subtitleFromContext(ctx);

            this.state.loading = true;
            try {
                const [points, mapConfig] = await Promise.all([
                    this._fetchPoints(model, method, kwargs),
                    this._fetchMapConfig(companyId),
                ]);
                this.state.points = points;
                this.mapConfig = mapConfig;
                this.state.mapWarning = this._mapWarningFromConfig(mapConfig);
            } finally {
                this.state.loading = false;
                this.state.count = (this.state.points && this.state.points.length) || 0;
            }
        });

        onMounted(() => {
            this._renderMap();
        });

        onWillUnmount(() => {
            this._destroyMap();
        });
    }

    _subtitleFromContext(ctx) {
        const model = ctx.map_model ? String(ctx.map_model) : "";
        const kwargs = ctx.map_kwargs || {};
        const parts = [];
        if (kwargs.visit_date) parts.push(String(kwargs.visit_date));
        if (model) parts.push(model);
        return parts.join(" • ");
    }

    _mapWarningFromConfig(mapConfig) {
        if (mapConfig.provider === "google_maps" && !mapConfig.google_maps_api_key) {
            return _t("Google Maps API key is not configured. Showing OpenStreetMap.");
        }
        return "";
    }

    async _fetchMapConfig(companyId) {
        try {
            return await this.orm.call("bquick.geolocation", "get_map_client_config", [
                companyId || false,
            ]);
        } catch {
            return {
                provider: "leaflet_osm",
                google_maps_api_key: false,
            };
        }
    }

    async _fetchPoints(model, method, kwargs) {
        if (!model || !method) {
            return [];
        }
        try {
            const result = await this.orm.call(model, method, [], { kwargs });
            return Array.isArray(result) ? result : [];
        } catch {
            return [];
        }
    }

    _normalizedPoints() {
        const points = [];
        for (const p of this.state.points || []) {
            if (p.lat === undefined || p.lon === undefined) {
                continue;
            }
            const lat = parseFloat(p.lat);
            const lon = parseFloat(p.lon);
            if (Number.isNaN(lat) || Number.isNaN(lon)) {
                continue;
            }
            points.push({
                lat,
                lon,
                title: p.title || "",
                subtitle: p.subtitle || "",
            });
        }
        return points;
    }

    _popupHtml(title, subtitle) {
        return subtitle
            ? `<div><div style="font-weight:600;margin-bottom:2px;">${escape(title)}</div><div class="text-muted">${escape(subtitle)}</div></div>`
            : `<div style="font-weight:600;">${escape(title)}</div>`;
    }

    async _renderMap() {
        const el = this.mapContainer.el;
        if (!el) {
            return;
        }

        this._destroyMap();

        const useGoogle =
            this.mapConfig.provider === "google_maps" &&
            Boolean(this.mapConfig.google_maps_api_key);

        if (useGoogle) {
            await this._renderGoogleMap(el);
        } else {
            this._renderLeafletMap(el);
        }
    }

    _renderLeafletMap(el) {
        if (typeof window.L === "undefined") {
            return;
        }
        const L = window.L;

        this._leafletMap = L.map(el, {
            zoomControl: true,
            attributionControl: true,
        });

        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: "&copy; OpenStreetMap contributors",
        }).addTo(this._leafletMap);

        this._leafletMarkersLayer = L.featureGroup().addTo(this._leafletMap);

        const bounds = [];
        for (const p of this._normalizedPoints()) {
            const marker = L.circleMarker([p.lat, p.lon], {
                radius: 7,
                color: "#111827",
                weight: 2,
                fillColor: "#e11d48",
                fillOpacity: 0.95,
            });
            marker.bindPopup(this._popupHtml(p.title, p.subtitle));
            marker.addTo(this._leafletMarkersLayer);
            bounds.push([p.lat, p.lon]);
        }

        if (bounds.length) {
            this._leafletMap.fitBounds(bounds, { padding: [30, 30] });
        } else {
            this._leafletMap.setView([DEFAULT_CENTER.lat, DEFAULT_CENTER.lng], DEFAULT_ZOOM);
        }
    }

    async _loadGoogleMaps(apiKey) {
        if (window.google && window.google.maps) {
            return window.google.maps;
        }

        return new Promise((resolve, reject) => {
            const callbackName = `bquickGoogleMapsInit_${Date.now()}`;
            window[callbackName] = () => {
                delete window[callbackName];
                if (window.google && window.google.maps) {
                    resolve(window.google.maps);
                } else {
                    reject(new Error("Google Maps failed to initialize."));
                }
            };

            const script = document.createElement("script");
            script.async = true;
            script.defer = true;
            script.onerror = () => {
                delete window[callbackName];
                reject(new Error("Failed to load Google Maps JavaScript API."));
            };
            script.src =
                "https://maps.googleapis.com/maps/api/js?key=" +
                encodeURIComponent(apiKey) +
                "&callback=" +
                encodeURIComponent(callbackName);
            document.head.appendChild(script);
        });
    }

    async _renderGoogleMap(el) {
        let mapsApi;
        try {
            mapsApi = await this._loadGoogleMaps(this.mapConfig.google_maps_api_key);
        } catch {
            this.state.mapWarning = _t(
                "Could not load Google Maps. Showing OpenStreetMap instead."
            );
            this._renderLeafletMap(el);
            return;
        }

        const points = this._normalizedPoints();
        const center = points.length
            ? { lat: points[0].lat, lng: points[0].lon }
            : DEFAULT_CENTER;

        this._googleMap = new mapsApi.Map(el, {
            center,
            zoom: points.length ? 12 : DEFAULT_ZOOM,
            mapTypeControl: true,
            streetViewControl: false,
            fullscreenControl: true,
        });
        this._googleInfoWindow = new mapsApi.InfoWindow();
        this._googleMarkers = [];

        const bounds = new mapsApi.LatLngBounds();
        for (const p of points) {
            const position = { lat: p.lat, lng: p.lon };
            const marker = new mapsApi.Marker({
                map: this._googleMap,
                position,
                title: p.title || "",
            });
            marker.addListener("click", () => {
                this._googleInfoWindow.setContent(this._popupHtml(p.title, p.subtitle));
                this._googleInfoWindow.open({
                    anchor: marker,
                    map: this._googleMap,
                });
            });
            this._googleMarkers.push(marker);
            bounds.extend(position);
        }

        if (points.length > 1) {
            this._googleMap.fitBounds(bounds, 30);
        } else if (points.length === 1) {
            this._googleMap.setCenter(bounds.getCenter());
            this._googleMap.setZoom(14);
        }
    }

    _destroyMap() {
        try {
            if (this._leafletMap) {
                this._leafletMap.remove();
            }
        } catch {
            // ignore
        }
        this._leafletMap = null;
        this._leafletMarkersLayer = null;

        if (this._googleMarkers) {
            for (const marker of this._googleMarkers) {
                marker.setMap(null);
            }
        }
        this._googleMarkers = [];
        this._googleInfoWindow = null;
        this._googleMap = null;
    }
}

registry.category("actions").add("bquick_geolocation_map", MapClientAction);

export default MapClientAction;
