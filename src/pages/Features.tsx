
import { useEffect, useRef, useState } from 'react'
import './Features.css'

import trioPeople from './web3-wallet-people.png'
import walletAppPhone from './wallet-app-phone.png'

/* =========================================================
   SAMPLE BITCOIN UTXOs
   Illustrative display data for the feature-page mockup.
========================================================= */

const UTXOS = [
  {
    id: 'UTXO #01',
    address: 'bc1q...8f2a',
    amount: '0.025 BTC',
    value: '$2,125.00',
    status: 'Confirmed',
    color: '#F7931A',
  },
  {
    id: 'UTXO #02',
    address: 'bc1q...4d91',
    amount: '0.018 BTC',
    value: '$1,530.00',
    status: 'Confirmed',
    color: '#F7931A',
  },
  {
    id: 'UTXO #03',
    address: 'bc1q...7c32',
    amount: '0.012 BTC',
    value: '$1,020.00',
    status: 'Confirmed',
    color: '#F7931A',
  },
  {
    id: 'UTXO #04',
    address: 'bc1q...2a65',
    amount: '0.008 BTC',
    value: '$680.00',
    status: 'Pending',
    color: '#F7931A',
  },
  {
    id: 'UTXO #05',
    address: 'bc1q...9e18',
    amount: '0.005 BTC',
    value: '$425.00',
    status: 'Confirmed',
    color: '#F7931A',
  },
]

const INTRO_FLOAT_COINS = [
  { symbol: '₿', top: '4%', left: '-4%', size: 46, delay: 0 },
  { symbol: '₿', top: '2%', left: '80%', size: 40, delay: 1.2 },
  { symbol: '₿', top: '86%', left: '90%', size: 38, delay: 2.4 },
  { symbol: '₿', top: '40%', left: '-8%', size: 36, delay: 3.1 },
  { symbol: '₿', top: '92%', left: '6%', size: 34, delay: 0.8 },
]

const SEND_PHONE_COINS = [
  { top: '2%', left: '-10%', size: 46, delay: 0 },
  { top: '14%', left: '90%', size: 38, delay: 1.4 },
  { top: '62%', left: '-12%', size: 40, delay: 2.6 },
  { top: '82%', left: '86%', size: 34, delay: 0.7 },
]

/* =========================================================
   SCROLL REVEAL
========================================================= */

function useInView<T extends HTMLElement>() {
  const ref = useRef<T | null>(null)
  const [inView, setInView] = useState(false)

  useEffect(() => {
    const element = ref.current
    if (!element) return

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true)
          observer.disconnect()
        }
      },
      { threshold: 0.3 },
    )

    observer.observe(element)

    return () => observer.disconnect()
  }, [])

  return [ref, inView] as const
}

function useScrollParallax<T extends HTMLElement>() {
  const ref = useRef<T | null>(null)

  useEffect(() => {
    const element = ref.current
    if (!element) return

    let ticking = false

    const update = () => {
      const rect = element.getBoundingClientRect()
      const viewportHeight = window.innerHeight || 1
      const progress = Math.min(
        1,
        Math.max(0, 1 - rect.top / viewportHeight),
      )

      element.style.setProperty('--scroll', progress.toFixed(3))
      ticking = false
    }

    const onScroll = () => {
      if (!ticking) {
        ticking = true
        requestAnimationFrame(update)
      }
    }

    update()

    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)

    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [])

  return ref
}

/* =========================================================
   ICONS
========================================================= */

function BitcoinIcon() {
  return (
    <svg
      viewBox="0 0 24 24"
      className="coin-chip-icon"
      aria-hidden="true"
    >
      <text
        x="12"
        y="17"
        textAnchor="middle"
        fontSize="16"
        fontWeight="700"
        fill="#fff"
      >
        ₿
      </text>
    </svg>
  )
}

function ShieldMiniIcon() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" aria-hidden="true">
      <path
        d="M12 3 L19 6 V11 C19 16 16 19.5 12 21 C8 19.5 5 16 5 11 V6 Z"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
    </svg>
  )
}

function SelectMiniIcon() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" aria-hidden="true">
      <rect x="4" y="4" width="16" height="16" rx="3" stroke="currentColor" strokeWidth="1.6" />
      <path d="M8 12 L11 15 L16 9" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function CoinMiniIcon() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="1.6" />
      <path d="M12 6 V18 M15 9 H10.5 A2 2 0 0 0 10.5 13 H13.5 A2 2 0 0 1 13.5 17 H9" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  )
}

function PhoneMiniIcon() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" aria-hidden="true">
      <rect x="7" y="2.5" width="10" height="19" rx="2" stroke="currentColor" strokeWidth="1.6" />
      <path d="M11 18.5 H13" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}

function ClockMiniIcon() {
  return (
    <svg viewBox="0 0 24 24" width="14" height="14" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="8.5" stroke="currentColor" strokeWidth="1.6" />
      <path d="M12 7.5 V12 L15.2 14" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function DocIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
      <path d="M7 3.5 H14.5 L18 7 V20.5 H7 Z" stroke="var(--color-accent)" strokeWidth="1.6" strokeLinejoin="round" />
      <path d="M9.5 12 h5 M9.5 15.5 h5 M9.5 8.5 h2.5" stroke="var(--color-accent)" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  )
}

function ShieldCheckIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
      <path
        d="M12 3 L19 6 V11 C19 16 16 19.5 12 21 C8 19.5 5 16 5 11 V6 Z"
        stroke="var(--color-accent)"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path d="M8.5 12 L11 14.5 L15.5 9.5" stroke="var(--color-accent)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function SwapIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" aria-hidden="true">
      <path d="M4 9 H16 M16 9 L12.5 5.5 M16 9 L12.5 12.5" stroke="var(--color-accent)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M20 15 H8 M8 15 L11.5 11.5 M8 15 L11.5 18.5" stroke="var(--color-accent)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

/* =========================================================
   HERO
========================================================= */

const INTRO_HIGHLIGHTS = [
  { label: 'UTXO Visibility', icon: <CoinMiniIcon /> },
  { label: 'Manual Coin Selection', icon: <SelectMiniIcon /> },
  { label: 'Transaction Control', icon: <ShieldMiniIcon /> },
  { label: 'Fee Awareness', icon: <ClockMiniIcon /> },
]

function IntroHero() {
  const [revealRef, inView] = useInView<HTMLDivElement>()
  const parallaxRef = useScrollParallax<HTMLDivElement>()

  const setSectionRef = (node: HTMLDivElement | null) => {
    revealRef.current = node
    parallaxRef.current = node
  }

  return (
    <section
      ref={setSectionRef}
      className={`intro-hero${inView ? ' in-view' : ''}`}
    >
      <div className="intro-parallax-copy">
        <div className="intro-copy stack enter-from-left">
          <h1 className="intro-heading">
            Advanced Coin Control.
            <span className="text-gradient"> Your Bitcoin, your choice.</span>
          </h1>

          <p className="intro-sub">
            Take a closer look at your Bitcoin UTXOs, choose which coins
            to use, understand transaction fees, and review every input
            before you confirm.
          </p>

          <ul className="highlight-row">
            {INTRO_HIGHLIGHTS.map((item) => (
              <li key={item.label} className="highlight-item">
                <span className="highlight-item-icon" aria-hidden="true">
                  {item.icon}
                </span>
                {item.label}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="intro-parallax-image">
        <div className="intro-trio enter-from-right">
          <img
            className="intro-trio-image"
            src={trioPeople}
            alt="People reviewing and managing their Bitcoin wallets"
          />

          <div className="intro-float-coins" aria-hidden="true">
            {INTRO_FLOAT_COINS.map((coin, index) => (
              <span
                key={index}
                className="coin-chip intro-float-coin"
                style={
                  {
                    background: '#F7931A',
                    top: coin.top,
                    left: coin.left,
                    width: coin.size,
                    height: coin.size,
                    animationDelay: `${coin.delay}s`,
                  } as React.CSSProperties
                }
              >
                <BitcoinIcon />
              </span>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

/* =========================================================
   UTXO VISIBILITY
========================================================= */

function AssetsBlock() {
  const [revealRef, inView] = useInView<HTMLDivElement>()
  const parallaxRef = useScrollParallax<HTMLDivElement>()

  const setSectionRef = (node: HTMLDivElement | null) => {
    revealRef.current = node
    parallaxRef.current = node
  }

  return (
    <section
      ref={setSectionRef}
      className={`feature-block reverse${inView ? ' in-view' : ''}`}
    >
      <div className="assets-parallax-copy">
        <div className="feature-copy stack enter-from-right">
          <h2 className="intro-heading">
            Know your coins.
            <span className="text-gradient"> Control your UTXOs.</span>
          </h2>

          <p>
            See your Bitcoin as individual unspent transaction outputs
            instead of treating your balance as one combined amount.
            Review each UTXO, its value, and its confirmation status to
            understand exactly which coins are available to use.
          </p>
        </div>
      </div>

      <div className="assets-parallax-card">
        <span className="card-glow" aria-hidden="true" />

        <div className="surface wallet-card enter-from-left">
          <div className="wallet-card-head">
            <span className="eyebrow">Available Bitcoin UTXOs</span>
            <span className="wallet-total">0.068 BTC</span>
          </div>

          <ul className="wallet-list">
            {UTXOS.map((utxo, index) => (
              <li
                key={utxo.id}
                className="wallet-row"
                style={{ '--i': index } as React.CSSProperties}
              >
                <span
                  className="coin-chip"
                  style={{ background: utxo.color }}
                  aria-hidden="true"
                >
                  <BitcoinIcon />
                </span>

                <div className="wallet-row-info">
                  <span className="wallet-row-name">{utxo.id}</span>
                  <span className="wallet-row-network muted">
                    {utxo.address} · {utxo.status}
                  </span>
                </div>

                <div className="wallet-row-amounts">
                  <span className="wallet-row-amount">{utxo.amount}</span>
                  <span className="wallet-row-value muted">
                    {utxo.value}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}

/* =========================================================
   MANUAL COIN SELECTION
========================================================= */

function SendBlock() {
  const [ref, inView] = useInView<HTMLDivElement>()

  return (
    <section
      ref={ref}
      className={`feature-block${inView ? ' in-view' : ''}`}
    >
      <div className="feature-copy stack enter-from-left">
        <h2 className="intro-heading">
          Choose your inputs.
          <span className="text-gradient"> Make every coin count.</span>
        </h2>

        <p>
          Select the Bitcoin UTXOs you want to use for a transaction.
          Understand which coins are included, review the selected
          amount, and make an informed choice before proceeding.
        </p>

        <div className="feature-tags">
          <span className="badge">
            <SelectMiniIcon />
            Manual Coin Selection
          </span>

          <span className="badge badge-new">
            <ClockMiniIcon />
            Fee Awareness
          </span>
        </div>
      </div>

      <div className="send-phone-wrap enter-from-right">
        <div className="send-phone-coins" aria-hidden="true">
          {SEND_PHONE_COINS.map((coin, index) => (
            <span
              key={index}
              className="coin-chip send-phone-coin"
              style={
                {
                  background: '#F7931A',
                  top: coin.top,
                  left: coin.left,
                  width: coin.size,
                  height: coin.size,
                  animationDelay: `${coin.delay}s`,
                } as React.CSSProperties
              }
            >
              <BitcoinIcon />
            </span>
          ))}
        </div>

        <img
          className="send-phone-image"
          src={walletAppPhone}
          alt="CoinStep wallet interface illustration"
        />
      </div>
    </section>
  )
}

/* =========================================================
   TRANSACTION REVIEW
========================================================= */

type SelectedCoin = {
  id: number
  label: string
  address: string
  amount: string
  status: 'Selected' | 'Available'
}

const SELECTED_COINS: SelectedCoin[] = [
  {
    id: 1,
    label: 'UTXO #01',
    address: 'bc1q...8f2a',
    amount: '0.025 BTC',
    status: 'Selected',
  },
  {
    id: 2,
    label: 'UTXO #02',
    address: 'bc1q...4d91',
    amount: '0.018 BTC',
    status: 'Selected',
  },
  {
    id: 3,
    label: 'UTXO #03',
    address: 'bc1q...7c32',
    amount: '0.012 BTC',
    status: 'Available',
  },
]

const HISTORY_STEPS = [
  {
    title: 'Select Transaction Inputs',
    desc: 'Choose the UTXOs you want to include in your Bitcoin transaction.',
    icon: <SelectMiniIcon />,
  },
  {
    title: 'Review Amounts and Fees',
    desc: 'Check the selected coin values, transaction amount, and applicable fee information.',
    icon: <DocIcon />,
  },
  {
    title: 'Confirm Before Signing',
    desc: 'Review the transaction details and selected inputs before you approve the transaction.',
    icon: <ShieldCheckIcon />,
  },
]

function TransactionHistoryBlock() {
  const [ref, inView] = useInView<HTMLDivElement>()

  return (
    <section
      ref={ref}
      className={`feature-block${inView ? ' in-view' : ''}`}
    >
      <div className="feature-copy stack enter-from-left">
        <h2>Every input. Clearly accounted for.</h2>

        <p>
          Coin control gives you a clearer view of the coins going into
          a transaction. Review your selected UTXOs, understand the
          amounts involved, and check the transaction before approval.
        </p>

        <ul className="history-steps">
          {HISTORY_STEPS.map((step) => (
            <li key={step.title} className="history-step">
              <span className="history-step-icon">{step.icon}</span>

              <div>
                <p className="history-step-title">{step.title}</p>
                <p className="history-step-desc">{step.desc}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div className="surface history-card enter-from-right">
        <div className="history-card-head">
          <span className="history-card-title">
            Transaction input review
          </span>
        </div>

        <ul className="history-list">
          {SELECTED_COINS.map((coin, index) => (
            <li
              key={coin.id}
              className="history-row"
              style={{ '--i': index } as React.CSSProperties}
            >
              <span
                className="history-row-icon"
                aria-hidden="true"
              >
                {coin.status === 'Selected' ? (
                  <SelectMiniIcon />
                ) : (
                  <CoinMiniIcon />
                )}
              </span>

              <div className="history-row-info">
                <span className="history-row-name">
                  {coin.label}
                </span>

                <span className="history-row-address muted">
                  {coin.address}
                </span>
              </div>

              <div className="history-row-amounts">
                <span className="history-row-amount">
                  {coin.amount}
                </span>

                <span
                  className={`history-status${
                    coin.status === 'Available' ? ' is-pending' : ''
                  }`}
                >
                  {coin.status}
                </span>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

/* =========================================================
   FEATURES PAGE
========================================================= */

export function Features() {
  return (
    <div className="page container features-page">
      <IntroHero />

      <AssetsBlock />

      <SendBlock />

      <TransactionHistoryBlock />
    </div>
  )
}
