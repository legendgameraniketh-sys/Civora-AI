import "leaflet/dist/leaflet.css";
import { Circle, CircleMarker, MapContainer, TileLayer } from "react-leaflet";

export default function SiteMap({ lat, lon, radius }: { lat: number; lon: number; radius: number }) {
  return (
    <div className="h-56 overflow-hidden rounded-lg border border-white/70">
      <MapContainer center={[lat, lon]} zoom={14} scrollWheelZoom={false} style={{ height: "100%", width: "100%" }}>
        <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
        <Circle center={[lat, lon]} radius={radius} pathOptions={{ color: "#10b981", weight: 1, fillOpacity: 0.08 }} />
        <CircleMarker center={[lat, lon]} radius={6} pathOptions={{ color: "#10b981", fillOpacity: 1 }} />
      </MapContainer>
    </div>
  );
}
