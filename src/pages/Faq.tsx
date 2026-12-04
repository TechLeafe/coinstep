
import {
  useMemo,
  useState,
  type ReactNode,
} from "react";

import "./Faq.css";


/* ============================================================
   TYPES
============================================================ */

interface Category {
  id: string;
  label: string;
  icon: ReactNode;
}

interface FaqItem {
  category: string;
  q: string;
  a: string;
}


/* ============================================================
   CATEGORY DATA
============================================================ */

const CATEGORIES: Category[] = [
  {
    id: "general",
    label: "Coin Control Basics",
    icon: <IconBulb />,
  },

  {
    id: "utxo",
    label: "UTXO Management",
    icon: <IconCard />,
  },

  {
    id: "transaction",
    label: "Transactions & Fees",
    icon: <IconRocket />,
  },

  {
    id: "privacy",
    label: "Privacy & Security",
    icon: <IconShieldLock />,
  },
];


/* ============================================================
   FAQ DATA
============================================================ */

const FAQS: FaqItem[] = [

  /* ==========================================================
     COIN CONTROL BASICS
  ========================================================== */

  {
    category: "general",

    q: "What is Advanced Coin Control?",

    a:
      "Advanced Coin Control gives users greater visibility and choice over the individual Bitcoin coins, known as UTXOs, used to fund a transaction. It helps users make more informed decisions about which coins to spend.",
  },

  {
    category: "general",

    q: "What does coin selection mean?",

    a:
      "Coin selection is the process of choosing which available UTXOs will be used as inputs for a Bitcoin transaction. The selection can affect transaction size, network fees, and privacy.",
  },

  {
    category: "general",

    q: "Why is coin control important?",

    a:
      "Coin control provides more visibility into how your Bitcoin is being spent. Instead of treating your balance as a single amount, it helps you understand and make deliberate choices about the individual UTXOs used in a transaction.",
  },


  /* ==========================================================
     UTXO MANAGEMENT
  ========================================================== */

  {
    category: "utxo",

    q: "What is a UTXO?",

    a:
      "UTXO stands for Unspent Transaction Output. It represents a specific amount of Bitcoin that has not yet been spent and can be used as an input in a future transaction.",
  },

  {
    category: "utxo",

    q: "Why does my Bitcoin balance contain multiple UTXOs?",

    a:
      "Your Bitcoin may arrive through multiple transactions. Each received output can remain separately spendable as a UTXO, so your total balance may consist of several individual outputs.",
  },

  {
    category: "utxo",

    q: "How do selected UTXOs affect a Bitcoin transaction?",

    a:
      "The selected UTXOs become the transaction inputs. Their combined value must cover the payment amount and transaction fee. Your selection can also affect transaction size and whether a change output is created.",
  },


  /* ==========================================================
     TRANSACTIONS & FEES
  ========================================================== */

  {
    category: "transaction",

    q: "How do transaction inputs affect Bitcoin fees?",

    a:
      "Each selected input contributes data to a Bitcoin transaction. Transactions with more or larger inputs can require more block space, which may increase the network fee.",
  },

  {
    category: "transaction",

    q: "What is a change output?",

    a:
      "When the selected UTXOs contain more Bitcoin than the payment and transaction fee require, the remaining amount may be returned to your wallet as a change output.",
  },

  {
    category: "transaction",

    q: "Why should I review a transaction before confirming it?",

    a:
      "Reviewing a transaction helps you check the recipient address, payment amount, selected inputs, estimated network fee, and any change output before approving the transaction.",
  },


  /* ==========================================================
     PRIVACY & SECURITY
  ========================================================== */

  {
    category: "privacy",

    q: "Can coin selection affect my Bitcoin privacy?",

    a:
      "Yes. Combining UTXOs from different sources in one transaction can create links between those outputs on the public blockchain. Careful coin selection can help users make more informed privacy decisions.",
  },

  {
    category: "privacy",

    q: "Should I combine all my UTXOs into one transaction?",

    a:
      "Not necessarily. Combining UTXOs may simplify your wallet's output structure, but it can also affect transaction fees and privacy. Consider the purpose of the transaction before combining individual outputs.",
  },

  {
    category: "privacy",

    q: "What should I check before approving a coin-controlled transaction?",

    a:
      "Review the recipient address, payment amount, selected UTXOs, total input value, estimated transaction fee, and change output. Make sure the transaction details match your intention before confirming.",
  },
];


/* ============================================================
   FAQ PAGE
============================================================ */

export function Faq() {

  /*
    Default category shown when FAQ page loads.
  */

  const [activeCategory, setActiveCategory] =
    useState<string>("general");


  /*
    null = no FAQ answer is open.

    All FAQ answers will be closed when
    the page initially loads.
  */

  const [openQuestion, setOpenQuestion] =
    useState<string | null>(null);


  /* ============================================================
     FILTER QUESTIONS BY CATEGORY
  ============================================================ */

  const visibleFaqs = useMemo(
    () =>
      FAQS.filter(
        (item) =>
          item.category === activeCategory,
      ),
    [activeCategory],
  );


  /* ============================================================
     CATEGORY CLICK
  ============================================================ */

  function handleCategoryClick(id: string) {

    /*
      Change selected category.
    */

    setActiveCategory(id);


    /*
      Close any FAQ answer that is currently open
      when another category is selected.
    */

    setOpenQuestion(null);
  }


  /* ============================================================
     QUESTION CLICK
  ============================================================ */

  function handleQuestionClick(question: string) {

    setOpenQuestion((currentQuestion) => {

      /*
        If clicked question is already open,
        close it.
      */

      if (currentQuestion === question) {
        return null;
      }


      /*
        Otherwise open clicked question.

        Only one FAQ can be open at a time.
      */

      return question;

    });
  }


  return (

    <main className="faq-page">


      {/* =====================================================
          HERO SECTION
      ====================================================== */}

      <section className="faq-hero">

        <div className="container faq-hero-inner">


          {/* ==============================
              HERO TEXT
          ============================== */}

          <div className="faq-hero-text">

            <h1 className="faq-hero-title">
              Frequently Asked Questions
            </h1>


            <p className="faq-hero-copy">

              Find clear answers about Bitcoin UTXOs,
              coin selection, transaction inputs,
              fees, and privacy. Explore the essentials
              of making more informed coin-control decisions.

            </p>

          </div>


          {/* =================================================
              3D QUESTION MARK + ORBITING ICONS
          ================================================== */}

          <div
            className="faq-hero-visual"
            aria-hidden="true"
          >

            <div className="faq-hero-mark-shell">


              {/* ==============================
                  ORBIT
              ============================== */}

              <div className="faq-hero-orbit">


                {/* TOP */}

                <span
                  className="
                    faq-hero-orbit-item
                    faq-hero-orbit-item--top
                  "
                >

                  <span className="faq-hero-orbit-badge">
                    <IconBulb />
                  </span>

                </span>


                {/* RIGHT */}

                <span
                  className="
                    faq-hero-orbit-item
                    faq-hero-orbit-item--right
                  "
                >

                  <span className="faq-hero-orbit-badge">
                    <IconCard />
                  </span>

                </span>


                {/* BOTTOM */}

                <span
                  className="
                    faq-hero-orbit-item
                    faq-hero-orbit-item--bottom
                  "
                >

                  <span className="faq-hero-orbit-badge">
                    <IconShieldLock />
                  </span>

                </span>


                {/* LEFT */}

                <span
                  className="
                    faq-hero-orbit-item
                    faq-hero-orbit-item--left
                  "
                >

                  <span className="faq-hero-orbit-badge">
                    <IconRocket />
                  </span>

                </span>

              </div>


              {/* ==============================
                  CENTER QUESTION MARK
              ============================== */}

              <span className="faq-hero-mark">

                <span className="faq-hero-mark-glyph">
                  ?
                </span>

              </span>

            </div>

          </div>

        </div>

      </section>


      {/* =====================================================
          MAIN CONTENT
      ====================================================== */}

      <div className="container">


        {/* ===================================================
            FAQ CATEGORY CARDS
        ==================================================== */}

        <div
          className="faq-categories"
          role="tablist"
          aria-label="FAQ categories"
        >

          {CATEGORIES.map((cat) => {

            const isActive =
              activeCategory === cat.id;


            return (

              <button
                key={cat.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                className={
                  "faq-category-card" +
                  (
                    isActive
                      ? " faq-category-card-active"
                      : ""
                  )
                }
                onClick={() =>
                  handleCategoryClick(cat.id)
                }
              >


                {/* =========================
                    CATEGORY ICON
                ========================= */}

                <span className="faq-category-icon">

                  <span className="faq-category-icon-spin">
                    {cat.icon}
                  </span>

                </span>


                {/* =========================
                    CATEGORY NAME
                ========================= */}

                <span className="faq-category-label">
                  {cat.label}
                </span>

              </button>

            );

          })}

        </div>


        {/* ===================================================
            FAQ ACCORDION
        ==================================================== */}

        <section className="section faq-accordion-section">

          <div className="stack faq-accordion-list">


            {visibleFaqs.map((item) => {


              /*
                Check whether current question
                is opened.
              */

              const isOpen =
                openQuestion === item.q;


              return (

                <div
                  key={item.q}
                  className={
                    "faq-pill" +
                    (
                      isOpen
                        ? " faq-pill-open"
                        : ""
                    )
                  }
                >


                  {/* =======================================
                      FAQ QUESTION
                  ======================================= */}

                  <button
                    type="button"
                    className="faq-pill-summary"
                    aria-expanded={isOpen}
                    onClick={() =>
                      handleQuestionClick(item.q)
                    }
                  >

                    <span>
                      {item.q}
                    </span>


                    {/* =========================
                        ARROW BUTTON
                    ========================= */}

                    <span
                      className="faq-toggle"
                      aria-hidden="true"
                    >

                      <IconChevron />

                    </span>

                  </button>


                  {/* =======================================
                      FAQ ANSWER
                  ======================================= */}

                  {isOpen && (

                    <div className="faq-pill-answer">

                      <p>
                        {item.a}
                      </p>

                    </div>

                  )}

                </div>

              );

            })}

          </div>

        </section>

      </div>

    </main>

  );
}


/* ============================================================
   ICON WRAPPER
============================================================ */

function iconWrap(
  children: ReactNode,
  size = 24,
) {

  return (

    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      fill="none"
      aria-hidden="true"
    >

      {children}

    </svg>

  );
}


/* ============================================================
   CHEVRON / ARROW ICON
============================================================ */

function IconChevron() {

  return (

    <svg
      viewBox="0 0 24 24"
      width="16"
      height="16"
      fill="none"
      aria-hidden="true"
    >

      <path
        d="M7 10l5 5 5-5"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

    </svg>

  );
}


/* ============================================================
   BULB ICON
============================================================ */

function IconBulb() {

  return iconWrap(

    <>

      <path
        d="M9 18h6M10 21h4"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />

      <path
        d="
          M12 3
          a6 6 0 0 0-3.5 10.9
          c.6.4.9 1 .9 1.7
          V16
          h5.2
          v-.4
          c0-.7.3-1.3.9-1.7
          A6 6 0 0 0 12 3z
        "
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />

    </>,

  );
}


/* ============================================================
   PAYMENT CARD ICON
============================================================ */

function IconCard() {

  return iconWrap(

    <>

      <rect
        x="3"
        y="6"
        width="18"
        height="13"
        rx="2"
        stroke="currentColor"
        strokeWidth="2"
      />

      <path
        d="M3 10h18"
        stroke="currentColor"
        strokeWidth="2"
      />

      <path
        d="M7 15h4"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />

    </>,

  );
}


/* ============================================================
   SECURITY SHIELD ICON
============================================================ */

function IconShieldLock() {

  return iconWrap(

    <>

      <path
        d="
          M12 3
          l7 3
          v5
          c0 4.5-3 8-7 10
          c-4-2-7-5.5-7-10
          V6
          l7-3z
        "
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />


      <rect
        x="9.5"
        y="11"
        width="5"
        height="4"
        rx="1"
        stroke="currentColor"
        strokeWidth="1.6"
      />


      <path
        d="
          M10.3 11
          V9.7
          a1.7 1.7 0 0 1 3.4 0
          V11
        "
        stroke="currentColor"
        strokeWidth="1.6"
      />

    </>,

  );
}


/* ============================================================
   ROCKET ICON
============================================================ */

function IconRocket() {

  return iconWrap(

    <>

      <path
        d="
          M12 2
          c3 1 5 4 5 8
          c0 2-1 4-2 5
          l-3 3
          l-3-3
          c-1-1-2-3-2-5
          c0-4 2-7 5-8z
        "
        stroke="currentColor"
        strokeWidth="2"
        strokeLinejoin="round"
      />


      <circle
        cx="12"
        cy="9"
        r="1.6"
        fill="currentColor"
      />


      <path
        d="M9 16l-2 4M15 16l2 4"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />

    </>,

  );
}
