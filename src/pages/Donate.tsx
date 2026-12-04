
import { useState } from "react";
import "./Donate.css";

import bitcoinQr from "../assets/bitcoin-donation-qr.jpg";

const BITCOIN_ADDRESS =
  "bc1qwldpkx80d9sdxvsanylq5lhr9eydvkhavafw57";

export function Donate() {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(BITCOIN_ADDRESS);
      setCopied(true);

      window.setTimeout(() => {
        setCopied(false);
      }, 2000);
    } catch {
      alert("Unable to copy. Please copy the address manually.");
    }
  };

  return (
    <section className="donate-page">
      <div className="donate-container">

        {/* HEADER */}
        <div className="donate-header">
          <span className="donate-label">
            SUPPORT COINSTEP
          </span>

          <h1>Support CoinStep</h1>

          <p>
            Your support helps us continue building and improving
            CoinStep. If you would like to contribute, you can
            send a Bitcoin donation using the details below.
          </p>
        </div>

        {/* DONATION CARD */}
        <div className="donate-card">

          {/* QR CODE */}
          <div className="donate-qr-section">
            <h2>Donate with Bitcoin</h2>

            <p>
              Scan the QR code using your Bitcoin wallet
              to make a donation.
            </p>

            <div className="donate-qr-wrapper">
              <img
                src={bitcoinQr}
                alt="CoinStep Bitcoin donation QR code"
                className="donate-qr-image"
              />
            </div>
          </div>

          {/* BITCOIN ADDRESS */}
          <div className="donate-address-section">
            <label htmlFor="bitcoin-address">
              Bitcoin Wallet Address
            </label>

            <div className="donate-address-box">
              <span
                id="bitcoin-address"
                className="donate-address-text"
              >
                {BITCOIN_ADDRESS}
              </span>

              <button
                type="button"
                className="donate-copy-button"
                onClick={handleCopy}
              >
                {copied ? "Copied!" : "Copy Address"}
              </button>
            </div>

            <p className="donate-warning">
              Please verify the Bitcoin address carefully
              before sending. Only send Bitcoin (BTC) to
              this address.
            </p>
          </div>

        </div>

        {/* THANK YOU */}
        <div className="donate-footer-text">
          <p>Thank you for supporting CoinStep!</p>
        </div>

      </div>
    </section>
  );
}
