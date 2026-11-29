import { useEffect, useState, type ComponentType, type SVGProps } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { ROTULOS } from "../format";
import type { Perfil } from "../types";
import * as I from "./Icones";
import { Aviso } from "./ui";

interface Item { para: string; rotulo: string; icone: ComponentType<SVGProps<SVGSVGElement>>; grupo?: string; movel?: boolean }

export const MENUS: Record<Perfil, Item[]> = {
  MEMBRO: [
    { para: "/app", rotulo: "Início", icone: I.Inicio, movel: true },
    { para: "/app/rede", rotulo: "Rede credenciada", icone: I.Mapa, movel: true },
    { para: "/app/agendamentos", rotulo: "Agendamentos", icone: I.Calendario, movel: true },
    { para: "/app/carteirinha", rotulo: "Carteirinha", icone: I.Cartao, movel: true },
    { para: "/app/planos", rotulo: "Meu plano", icone: I.Planos, grupo: "Plano e pagamentos" },
    { para: "/app/faturas", rotulo: "Faturas", icone: I.Fatura },
    { para: "/app/historico", rotulo: "Histórico de uso", icone: I.Historico },
    { para: "/app/recomendacoes", rotulo: "Recomendações", icone: I.Faisca, grupo: "Ajuda" },
    { para: "/app/assistente", rotulo: "Assistente virtual", icone: I.Chat },
    { para: "/app/suporte", rotulo: "Suporte", icone: I.Suporte },
  ],
  EMPRESA: [
    { para: "/app", rotulo: "Início", icone: I.Inicio, movel: true },
    { para: "/app/empresa/colaboradores", rotulo: "Colaboradores", icone: I.Pessoas, movel: true },
    { para: "/app/empresa/plano", rotulo: "Plano corporativo", icone: I.Planos },
    { para: "/app/faturas", rotulo: "Faturas", icone: I.Fatura, movel: true },
    { para: "/app/relatorios", rotulo: "Relatórios", icone: I.Grafico },
    { para: "/app/suporte", rotulo: "Suporte", icone: I.Suporte },
  ],
  PARCEIRO: [
    { para: "/app", rotulo: "Início", icone: I.Inicio, movel: true },
    { para: "/app/parceiro/agenda", rotulo: "Agenda", icone: I.Calendario, movel: true },
    { para: "/app/parceiro/checkin", rotulo: "Check-in", icone: I.Qr, movel: true },
    { para: "/app/parceiro/avaliacoes", rotulo: "Avaliações", icone: I.Estrela },
    { para: "/app/relatorios", rotulo: "Relatórios", icone: I.Grafico },
    { para: "/app/suporte", rotulo: "Suporte", icone: I.Suporte },
  ],
  ADMIN: [
    { para: "/app", rotulo: "Dashboard", icone: I.Grafico, movel: true },
    { para: "/app/admin/unidades", rotulo: "Rede credenciada", icone: I.Predio, grupo: "Cadastros", movel: true },
    { para: "/app/admin/planos", rotulo: "Planos", icone: I.Planos },
    { para: "/app/admin/usuarios", rotulo: "Usuários", icone: I.Pessoas },
    { para: "/app/admin/empresas", rotulo: "Empresas", icone: I.Predio },
    { para: "/app/faturas", rotulo: "Faturas", icone: I.Fatura, grupo: "Acompanhamento" },
    { para: "/app/relatorios", rotulo: "Relatórios", icone: I.Lista, movel: true },
    { para: "/app/admin/logs", rotulo: "Logs de auditoria", icone: I.Escudo },
    { para: "/app/suporte", rotulo: "Chamados", icone: I.Suporte },
    { para: "/app/admin/comunicados", rotulo: "Comunicados", icone: I.Megafone },
  ],
};

export default function Layout() {
  const { usuario, sair } = useAuth();
  const navegar = useNavigate();
  const local = useLocation();
  const [naoLidas, setNaoLidas] = useState(0);
  const [menuAberto, setMenuAberto] = useState(false);

  useEffect(() => {
    let ativo = true;
    const buscar = () =>
      api.get<{ nao_lidas: number }>("/api/notificacoes", { somente_nao_lidas: true, limite: 1 })
        .then((r) => ativo && setNaoLidas(r.nao_lidas)).catch(() => {});
    buscar();
    const id = setInterval(buscar, 60000);
    return () => { ativo = false; clearInterval(id); };
  }, [local.pathname]);

  useEffect(() => setMenuAberto(false), [local.pathname]);

  if (!usuario) return null;
  const itens = MENUS[usuario.perfil];
  const finais: Item[] = [
    { para: "/app/notificacoes", rotulo: "Notificações", icone: I.Sino, grupo: "Conta" },
    { para: "/app/perfil", rotulo: "Meu perfil", icone: I.Usuario },
  ];

  const encerrar = () => {
    sair();
    navegar("/login");
  };

  return (
    <div className={`app${menuAberto ? " menu-movel-aberto" : ""}`}>
      <a href="#conteudo" className="sr-only">Pular para o conteúdo</a>
      <aside className="menu" aria-label="Menu principal">
        <Link to="/app" className="marca"><img src="/icone.svg" alt="" /><span>fevira</span></Link>
        <nav>
          {[...itens, ...finais].map((item) => (
            <div key={item.para}>
              {item.grupo && <div className="menu-grupo">{item.grupo}</div>}
              <NavLink to={item.para} end={item.para === "/app"} className="item">
                <item.icone />
                {item.rotulo}
                {item.para === "/app/notificacoes" && naoLidas > 0 && (
                  <span className="contador" aria-label={`${naoLidas} não lidas`}>{naoLidas}</span>
                )}
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="menu-rodape">
          <strong>{usuario.nome}</strong>
          {usuario.empresa_nome ?? usuario.unidade_nome ?? ROTULOS.perfil[usuario.perfil]}
          <div><button className="btn btn-fantasma btn-pequeno" onClick={encerrar}><I.Sair width={16} /> Sair</button></div>
        </div>
      </aside>

      <main className="conteudo" id="conteudo">
        <div className="topo-movel">
          <Link to="/app" className="marca"><img src="/icone.svg" alt="" width={30} /><span>fevira</span></Link>
          <Link to="/app/notificacoes" className="btn btn-fantasma" aria-label={`Notificações (${naoLidas} não lidas)`}>
            <I.Sino width={22} />{naoLidas > 0 && <span className="selo selo-aviso">{naoLidas}</span>}
          </Link>
        </div>
        <div className="conteudo-interno">
          {usuario.deve_trocar_senha && !local.pathname.startsWith("/app/perfil") && (
            <Aviso tipo="atencao" acoes={<Link className="btn btn-secundario btn-pequeno" to="/app/perfil?aba=senha">Trocar senha</Link>}>
              Você entrou com uma senha provisória. Crie uma senha pessoal para proteger sua conta.
            </Aviso>
          )}
          <Outlet />
        </div>
      </main>

      <nav className="barra-movel" aria-label="Navegação rápida">
        {itens.filter((i) => i.movel).slice(0, 4).map((item) => (
          <NavLink key={item.para} to={item.para} end={item.para === "/app"}>
            <item.icone />{item.rotulo.split(" ")[0]}
          </NavLink>
        ))}
        <button onClick={() => setMenuAberto(true)} aria-expanded={menuAberto}><I.Menu />Mais</button>
      </nav>
      {menuAberto && <div style={{ position: "fixed", inset: "0 0 0 75%", zIndex: 951 }} onClick={() => setMenuAberto(false)} aria-hidden="true" />}
    </div>
  );
}
