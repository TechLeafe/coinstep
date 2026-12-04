
import {
  Route,
  Routes,
  useLocation,
} from "react-router-dom";

import { useEffect } from "react";

import { Navbar } from "./components/Navbar";
import { Footer } from "./components/Footer";

import Chatbot from "./components/chatbot/chatbot";

// Home page disabled
// import { Home } from "./pages/Home";

import { Features } from "./pages/Features";
import { Build } from "./pages/Build";
import Developer from "./pages/Developer";
import ApiDocumentation from "./pages/ApiDocumentation/ApiDocumentation";
import { About } from "./pages/About";
import { Faq } from "./pages/Faq";
import { Platform } from "./pages/Platform";
import { Donate } from "./pages/Donate";

export default function App() {
  const location = useLocation();

  const isAboutPage =
    location.pathname === "/about";

  // Scroll to top whenever route changes
  useEffect(() => {
    window.scrollTo({
      top: 0,
      left: 0,
      behavior: "auto",
    });
  }, [location.pathname]);

  return (
    <>
      <Navbar />

      <main>
        <Routes>
          {/* PLATFORM */}
          <Route
            path="/"
            element={<Platform />}
          />

          <Route
            path="/platform"
            element={<Platform />}
          />

          {/* FEATURES */}
          <Route
            path="/features"
            element={<Features />}
          />

          {/* BUILD */}
          <Route
            path="/build"
            element={<Build />}
          />

          {/* DEVELOPER */}
          <Route
            path="/developer"
            element={<Developer />}
          />

          {/* API DOCUMENTATION */}
          <Route
            path="/api-docs"
            element={<ApiDocumentation />}
          />

          {/* FAQ */}
          <Route
            path="/faq"
            element={<Faq />}
          />

          {/* ABOUT */}
          <Route
            path="/about"
            element={<About />}
          />

          {/* DONATE */}
          <Route
            path="/donate"
            element={<Donate />}
          />

        </Routes>
      </main>

      {/* Footer shows on all pages except About */}
      {!isAboutPage && <Footer />}

      <Chatbot />
    </>
  );
}
