import { Link, useLocation } from "react-router";

const LINKS: Array<[string, string]> = [
  ["/", "Обзор"],
  ["/lab", "Лаборатория"],
  ["/curves", "Кривые"],
  ["/channels", "Каналы"],
  ["/abstain", "Абстенция"],
  ["/report", "Отчёт"],
];

export default function Header() {
  const { pathname } = useLocation();
  return (
    <div className="header">
      <span className="brand">MI-Degradation-Lab</span>
      <nav>
        {LINKS.map(([to, label]) => (
          <Link
            key={to}
            to={to}
            className={pathname === to ? "active" : undefined}
          >
            {label}
          </Link>
        ))}
      </nav>
    </div>
  );
}
