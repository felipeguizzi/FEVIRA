import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, definirAoExpirar, salvarToken, temToken } from "./api";
import type { Usuario } from "./types";

interface ContextoAuth {
  usuario: Usuario | null;
  carregando: boolean;
  sessaoExpirada: boolean;
  entrar: (email: string, senha: string) => Promise<Usuario>;
  entrarComToken: (token: string) => Promise<Usuario>;
  sair: () => void;
  recarregar: () => Promise<void>;
}

const Contexto = createContext<ContextoAuth | null>(null);

export function ProvedorAuth({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [sessaoExpirada, setSessaoExpirada] = useState(false);

  const recarregar = useCallback(async () => {
    if (!temToken()) {
      setUsuario(null);
      return;
    }
    try {
      setUsuario(await api.get<Usuario>("/api/auth/me"));
    } catch {
      setUsuario(null);
    }
  }, []);

  useEffect(() => {
    definirAoExpirar(() => {
      setUsuario(null);
      setSessaoExpirada(true);
    });
    recarregar().finally(() => setCarregando(false));
  }, [recarregar]);

  const entrarComToken = useCallback(async (token: string) => {
    salvarToken(token);
    const me = await api.get<Usuario>("/api/auth/me");
    setUsuario(me);
    setSessaoExpirada(false);
    return me;
  }, []);

  const entrar = useCallback(async (email: string, senha: string) => {
    const r = await api.post<{ access_token: string }>("/api/auth/login", { email, senha });
    return entrarComToken(r.access_token);
  }, [entrarComToken]);

  const sair = useCallback(() => {
    salvarToken(null);
    setUsuario(null);
  }, []);

  const valor = useMemo(
    () => ({ usuario, carregando, sessaoExpirada, entrar, entrarComToken, sair, recarregar }),
    [usuario, carregando, sessaoExpirada, entrar, entrarComToken, sair, recarregar],
  );
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useAuth() {
  const ctx = useContext(Contexto);
  if (!ctx) throw new Error("useAuth deve ser usado dentro de ProvedorAuth");
  return ctx;
}
