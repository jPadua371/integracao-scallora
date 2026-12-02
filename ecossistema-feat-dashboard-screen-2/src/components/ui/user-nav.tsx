"use client";

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  fetchCurrentUser,
  getCachedUser,
  logout,
  USER_UPDATED_EVENT,
  type UserProfile,
} from "@/services/authApi";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  CircleUserRound,
  CreditCard,
  Settings,
  LogOut,
} from "lucide-react";

function getInitials(name?: string, email?: string): string {
  const source = (name || email || "").trim();
  if (!source) return "SC";
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

export function UserNav() {
  const navigate = useNavigate();
  const [user, setUser] = useState<UserProfile | null>(() => getCachedUser());

  useEffect(() => {
    let active = true;
    const syncCached = () => {
      if (active) setUser(getCachedUser());
    };
    window.addEventListener(USER_UPDATED_EVENT, syncCached);
    fetchCurrentUser().then((loaded) => {
      if (active && loaded) setUser(loaded);
    });
    return () => {
      active = false;
      window.removeEventListener(USER_UPDATED_EVENT, syncCached);
    };
  }, []);

  const displayName = user?.nome || user?.username || "Usuário";
  const displayEmail = user?.email || user?.username || "";
  const initials = getInitials(user?.nome, displayEmail);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button className="flex h-10 w-10 items-center justify-center rounded-xl border border-gray-200 dark:border-gray-800 bg-white dark:bg-gray-900 text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 transition-colors focus:outline-none shadow-xs">
          <Avatar className="size-8">
            <AvatarImage src="" />
            <AvatarFallback className="bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-400 font-semibold text-xs">
              {initials}
            </AvatarFallback>
          </Avatar>
        </button>
      </DropdownMenuTrigger>

      <DropdownMenuContent align="end" className="w-64 rounded-xl bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800">
        <DropdownMenuLabel className="flex items-center gap-3 px-3 py-3">
          <Avatar className="size-9 shrink-0">
            <AvatarFallback className="bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-400 font-semibold text-xs">
              {initials}
            </AvatarFallback>
          </Avatar>
          <div className="flex flex-col min-w-0">
            <span className="text-sm font-semibold text-slate-900 dark:text-slate-100 truncate">
              {displayName}
            </span>
            {displayEmail && (
              <span className="text-xs text-slate-500 dark:text-slate-400 truncate">
                {displayEmail}
              </span>
            )}
            {user?.nicho && (
              <span className="text-[11px] font-medium text-blue-600 dark:text-blue-400 truncate mt-0.5">
                Nicho: {user.nicho}
              </span>
            )}
            {user?.telefone && (
              <span className="text-[11px] text-slate-500 dark:text-slate-400 truncate">
                {user.telefone}
              </span>
            )}
          </div>
        </DropdownMenuLabel>

        <DropdownMenuSeparator className="bg-slate-100 dark:bg-slate-800" />

        <DropdownMenuItem
          onClick={() => navigate("/settings?tab=account")}
          className="p-2 text-sm font-medium text-slate-700 dark:text-slate-300 cursor-pointer gap-2 focus:bg-slate-100 dark:focus:bg-slate-800"
        >
          <CircleUserRound size={16} />
          <span>Meu Perfil</span>
        </DropdownMenuItem>

        <DropdownMenuItem className="p-2 text-sm font-medium text-slate-700 dark:text-slate-300 cursor-pointer gap-2 focus:bg-slate-100 dark:focus:bg-slate-800">
          <CreditCard size={16} />
          <span>Minha Assinatura</span>
        </DropdownMenuItem>

        <DropdownMenuSeparator className="bg-slate-100 dark:bg-slate-800" />

        <DropdownMenuItem 
          onClick={() => navigate("/settings")}
          className="p-2 text-sm font-medium text-slate-700 dark:text-slate-300 cursor-pointer gap-2 focus:bg-slate-100 dark:focus:bg-slate-800"
        >
          <Settings size={16} />
          <span>Configurações</span>
        </DropdownMenuItem>

        <DropdownMenuSeparator className="bg-slate-100 dark:bg-slate-800" />

        <DropdownMenuItem
          onClick={() => {
            logout();
            navigate("/login");
          }}
          className="p-2 text-sm font-medium text-red-600 dark:text-red-400 cursor-pointer gap-2 focus:bg-red-50 dark:focus:bg-red-950/30"
        >
          <LogOut size={16} />
          <span>Sair</span>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}