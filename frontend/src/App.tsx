import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Dashboard from "./pages/Dashboard";
import NewProject from "./pages/NewProject";
import Analysis from "./pages/Analysis";
import NegotiationRoom from "./pages/NegotiationRoom";
import CitizenVoice from "./pages/CitizenVoice";
import Reports from "./pages/Reports";
import SettingsPage from "./pages/Settings";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/new" element={<NewProject />} />
        <Route path="/analysis" element={<Analysis />} />
        <Route path="/negotiation" element={<NegotiationRoom />} />
        <Route path="/citizen" element={<CitizenVoice />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Routes>
    </Layout>
  );
}
