"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn, Icon, type IconName } from "@/components/ui";
import type { User } from "@/lib/vehicles";

export interface NavItem {
  href: string;
  label: string;
  icon: IconName;
  role?: string;
}

const mainItems: NavItem[] = [
  { href: "/araclar", label: "Araçlarım", icon: "car" },
  { href: "/vakalar", label: "Vakalarım", icon: "clipboard" },
  { href: "/ustaya-sor", label: "Ustaya Sor", icon: "chat" },
  { href: "/servisler", label: "Servisler", icon: "pin" },
];

const staffItems: NavItem[] = [
  { href: "/usta", label: "Usta paneli", icon: "wrench", role: "mechanic" },
  { href: "/servis-yonetimi", label: "Servis yönetimi", icon: "building", role: "service_manager" },
  { href: "/yonetim/katalog", label: "Katalog yönetimi", icon: "database", role: "platform_admin" },
  { href: "/yonetim/ustalar", label: "Usta doğrulama", icon: "shield", role: "platform_admin" },
  { href: "/yonetim/pilot", label: "Pilot panosu", icon: "chart", role: "platform_admin" },
];

const accountItem: NavItem = { href: "/hesap", label: "Hesabım", icon: "user" };

const staffFor = (user: User | null) =>
  staffItems.filter((item) => item.role && user?.roles.includes(item.role));

export const pagesFor = (user: User): NavItem[] => [...mainItems, ...staffFor(user), accountItem];

function useIsActive() {
  const pathname = usePathname() ?? "";
  return (href: string) => pathname === href || pathname.startsWith(`${href}/`);
}

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/" className="flex min-h-11 items-center gap-space-xs font-semibold text-ink">
      <span className="flex size-9 items-center justify-center rounded-control bg-brand-600 text-white">
        <Icon name="car" />
      </span>
      <span className={compact ? "sr-only sm:not-sr-only" : undefined}>Akıllı Oto Servis</span>
    </Link>
  );
}

function SidebarLink({ item, active }: { item: NavItem; active: boolean }) {
  return (
    <Link
      href={item.href}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex min-h-11 items-center gap-space-sm rounded-control px-space-sm font-medium transition-colors",
        active
          ? "bg-brand-500/15 text-brand-200"
          : "text-ink-muted hover:bg-surface-raised hover:text-ink",
      )}
    >
      <Icon name={item.icon} />
      {item.label}
    </Link>
  );
}

export function Sidebar({ user, onLogout }: { user: User | null; onLogout: () => void }) {
  const isActive = useIsActive();
  const staff = staffFor(user);
  return (
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col gap-space-md overflow-y-auto border-r border-surface-border bg-surface-muted p-space-md lg:flex">
      <Brand />
      <nav aria-label="Ana menü" className="flex flex-col gap-space-2xs">
        {mainItems.map((item) => (
          <SidebarLink key={item.href} item={item} active={isActive(item.href)} />
        ))}
        {staff.length > 0 && (
          <p className="mt-space-sm px-space-sm text-caption font-semibold text-ink-muted">
            Yönetim
          </p>
        )}
        {staff.map((item) => (
          <SidebarLink key={item.href} item={item} active={isActive(item.href)} />
        ))}
      </nav>
      {user && (
        <div className="mt-auto flex flex-col gap-space-2xs border-t border-surface-border pt-space-md">
          <SidebarLink item={accountItem} active={isActive(accountItem.href)} />
          <button
            type="button"
            onClick={onLogout}
            className="flex min-h-11 items-center gap-space-sm rounded-control px-space-sm font-medium text-ink-muted hover:bg-surface-raised hover:text-ink"
          >
            <Icon name="logout" />
            Çıkış
          </button>
          <p className="truncate px-space-sm text-caption text-ink-muted" title={user.email}>
            {user.email}
          </p>
        </div>
      )}
    </aside>
  );
}

/** Role pages do not fit in the bottom bar; they get their own scrollable strip on small screens. */
export function StaffStrip({ user }: { user: User | null }) {
  const isActive = useIsActive();
  const staff = staffFor(user);
  if (staff.length === 0) return null;
  return (
    <nav
      aria-label="Yönetim menüsü"
      className="flex gap-space-xs overflow-x-auto border-b border-surface-border bg-surface-muted px-space-md py-space-xs lg:hidden"
    >
      {staff.map((item) => (
        <Link
          key={item.href}
          href={item.href}
          aria-current={isActive(item.href) ? "page" : undefined}
          className={cn(
            "flex min-h-10 shrink-0 items-center gap-space-xs rounded-full border px-space-sm text-caption font-medium",
            isActive(item.href)
              ? "border-brand-400 bg-brand-500/15 text-brand-200"
              : "border-surface-border text-ink-muted",
          )}
        >
          <Icon name={item.icon} className="size-4" />
          {item.label}
        </Link>
      ))}
    </nav>
  );
}

export function BottomNav() {
  const isActive = useIsActive();
  return (
    <nav
      aria-label="Alt menü"
      className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-surface-border bg-surface-muted pb-[env(safe-area-inset-bottom)] lg:hidden"
    >
      {[...mainItems, accountItem].map((item) => {
        const active = isActive(item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex min-h-16 min-w-0 flex-col items-center justify-center gap-space-2xs text-caption font-medium max-[359px]:text-[0.6875rem]",
              active ? "text-brand-300" : "text-ink-muted",
            )}
          >
            <Icon name={item.icon} />
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
