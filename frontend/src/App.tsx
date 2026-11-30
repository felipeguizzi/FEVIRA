import type { ReactElement } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { Carregando, Vazio } from "./components/ui";
import type { Perfil } from "./types";

import InicioAdmin from "./pages/admin/InicioAdmin";
import { ComunicadosAdmin, EmpresasAdmin, LogsAdmin, PlanosAdmin, UsuariosAdmin } from "./pages/admin/Gestao";
import UnidadesAdmin from "./pages/admin/Unidades";
import Faturas from "./pages/comum/Faturas";
import Notificacoes from "./pages/comum/Notificacoes";
import Pagamento from "./pages/comum/Pagamento";
import Perfil_ from "./pages/comum/Perfil";
import Rede from "./pages/comum/Rede";
import Relatorios from "./pages/comum/Relatorios";
import { Suporte, TicketDetalhe } from "./pages/comum/Suporte";
import UnidadeDetalhe from "./pages/comum/UnidadeDetalhe";
import { Colaboradores, InicioEmpresa, PlanoEmpresa } from "./pages/empresa/Empresa";
import Agendamentos from "./pages/membro/Agendamentos";
import Assistente from "./pages/membro/Assistente";
import Carteirinha from "./pages/membro/Carteirinha";
import Historico from "./pages/membro/Historico";
import InicioMembro from "./pages/membro/InicioMembro";
import MeuPlano from "./pages/membro/MeuPlano";
import Recomendacoes from "./pages/membro/Recomendacoes";
import { AgendaParceiro, AvaliacoesParceiro, Checkin, InicioParceiro } from "./pages/parceiro/Parceiro";
import Cadastro from "./pages/publico/Cadastro";
import Entrar from "./pages/publico/Entrar";
import PaginaInicial from "./pages/publico/Inicio";
import Privacidade from "./pages/publico/Privacidade";
import Servidor from "./pages/publico/Servidor";
import { precisaConfigurarServidor } from "./plataforma";

/** Exige login; redireciona para /login guardando o destino. */
function Protegida({ children }: { children: ReactElement }) {
  const { usuario, carregando } = useAuth();
  const local = useLocation();
  if (carregando) return <Carregando />;
  if (!usuario) return <Navigate to="/login" replace state={{ de: local.pathname + local.search }} />;
  return children;
}

/** Restringe a rota a perfis específicos (controle de permissões no frontend; o backend também valida). */
function Somente({ perfis, children }: { perfis: Perfil[]; children: ReactElement }) {
  const { usuario } = useAuth();
  if (!usuario || !perfis.includes(usuario.perfil)) {
    return (
      <Vazio titulo="Acesso não permitido" acao={<Link className="btn btn-primario" to="/app">Voltar ao início</Link>}>
        Seu perfil não tem permissão para acessar esta página.
      </Vazio>
    );
  }
  return children;
}

function InicioPorPerfil() {
  const { usuario } = useAuth();
  if (usuario?.perfil === "ADMIN") return <InicioAdmin />;
  if (usuario?.perfil === "EMPRESA") return <InicioEmpresa />;
  if (usuario?.perfil === "PARCEIRO") return <InicioParceiro />;
  return <InicioMembro />;
}

const NaoEncontrada = () => (
  <div className="secao"><Vazio titulo="Página não encontrada" acao={<Link className="btn btn-primario" to="/">Ir para o início</Link>}>
    O endereço pode ter mudado ou não existe mais.</Vazio></div>
);

export default function App() {
  const local = useLocation();
  // Aplicativo Android: antes de tudo, é preciso informar o endereço do servidor.
  if (precisaConfigurarServidor() && local.pathname !== "/servidor") return <Navigate to="/servidor" replace />;
  const M: Perfil[] = ["MEMBRO"];
  const E: Perfil[] = ["EMPRESA"];
  const P: Perfil[] = ["PARCEIRO"];
  const A: Perfil[] = ["ADMIN"];
  return (
    <Routes>
      <Route path="/" element={<PaginaInicial />} />
      <Route path="/login" element={<Entrar />} />
      <Route path="/cadastro" element={<Cadastro />} />
      <Route path="/privacidade" element={<Privacidade />} />
      <Route path="/servidor" element={<Servidor />} />
      <Route path="/rede" element={<Rede publico />} />
      <Route path="/rede/:id" element={<UnidadeDetalhe publico />} />

      <Route path="/app" element={<Protegida><Layout /></Protegida>}>
        <Route index element={<InicioPorPerfil />} />
        {/* beneficiário */}
        <Route path="rede" element={<Somente perfis={M}><Rede /></Somente>} />
        <Route path="unidades/:id" element={<UnidadeDetalhe />} />
        <Route path="agendamentos" element={<Somente perfis={M}><Agendamentos /></Somente>} />
        <Route path="carteirinha" element={<Somente perfis={M}><Carteirinha /></Somente>} />
        <Route path="planos" element={<Somente perfis={M}><MeuPlano /></Somente>} />
        <Route path="historico" element={<Somente perfis={M}><Historico /></Somente>} />
        <Route path="recomendacoes" element={<Somente perfis={M}><Recomendacoes /></Somente>} />
        <Route path="assistente" element={<Somente perfis={M}><Assistente /></Somente>} />
        {/* financeiro (beneficiário, empresa e admin) */}
        <Route path="faturas" element={<Somente perfis={["MEMBRO", "EMPRESA", "ADMIN"]}><Faturas /></Somente>} />
        <Route path="pagamento/:id" element={<Somente perfis={["MEMBRO", "EMPRESA", "ADMIN"]}><Pagamento /></Somente>} />
        {/* empresa */}
        <Route path="empresa" element={<Navigate to="/app/empresa/colaboradores" replace />} />
        <Route path="empresa/colaboradores" element={<Somente perfis={E}><Colaboradores /></Somente>} />
        <Route path="empresa/plano" element={<Somente perfis={E}><PlanoEmpresa /></Somente>} />
        {/* parceiro */}
        <Route path="parceiro/agenda" element={<Somente perfis={P}><AgendaParceiro /></Somente>} />
        <Route path="parceiro/checkin" element={<Somente perfis={P}><Checkin /></Somente>} />
        <Route path="parceiro/avaliacoes" element={<Somente perfis={P}><AvaliacoesParceiro /></Somente>} />
        {/* administração */}
        <Route path="admin/unidades" element={<Somente perfis={A}><UnidadesAdmin /></Somente>} />
        <Route path="admin/planos" element={<Somente perfis={A}><PlanosAdmin /></Somente>} />
        <Route path="admin/usuarios" element={<Somente perfis={A}><UsuariosAdmin /></Somente>} />
        <Route path="admin/empresas" element={<Somente perfis={A}><EmpresasAdmin /></Somente>} />
        <Route path="admin/logs" element={<Somente perfis={A}><LogsAdmin /></Somente>} />
        <Route path="admin/comunicados" element={<Somente perfis={A}><ComunicadosAdmin /></Somente>} />
        {/* comuns */}
        <Route path="relatorios" element={<Somente perfis={["ADMIN", "EMPRESA", "PARCEIRO"]}><Relatorios /></Somente>} />
        <Route path="suporte" element={<Suporte />} />
        <Route path="suporte/:id" element={<TicketDetalhe />} />
        <Route path="notificacoes" element={<Notificacoes />} />
        <Route path="perfil" element={<Perfil_ />} />
        <Route path="*" element={<Vazio titulo="Página não encontrada" acao={<Link className="btn btn-primario" to="/app">Voltar ao início</Link>} />} />
      </Route>
      <Route path="*" element={<NaoEncontrada />} />
    </Routes>
  );
}
