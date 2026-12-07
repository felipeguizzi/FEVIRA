import { useEffect } from "react";
import { Link } from "react-router-dom";
import { api } from "../../api";
import { useAuth } from "../../auth";
import CartaoFevira from "../../components/Carteirinha";
import ListaPlanos from "../../components/ListaPlanos";
import { useDados } from "../../components/ui";
import type { Plano } from "../../types";

export function TopoPublico() {
  const { usuario } = useAuth();
  return (
    <header className="publico-topo">
      <Link to="/" className="marca"><img src="/icone.svg" alt="" width={34} /><span>fevira</span></Link>
      <nav aria-label="Navegação do site">
        <Link className="btn btn-fantasma" to="/rede">Rede credenciada</Link>
        <a className="btn btn-fantasma" href="/#planos">Planos</a>
        {usuario ? (
          <Link className="btn btn-primario" to="/app">Acessar minha conta</Link>
        ) : (
          <>
            <Link className="btn btn-secundario" to="/login">Entrar</Link>
            <Link className="btn btn-primario" to="/cadastro">Criar conta</Link>
          </>
        )}
      </nav>
    </header>
  );
}

export function RodapePublico() {
  return (
    <footer className="rodape-publico">
      <span>Fevira – projeto acadêmico da disciplina Fábrica de Software. Unidades e pessoas exibidas são fictícias.</span>
      <span><Link to="/privacidade">Privacidade e LGPD</Link>. Em emergências, ligue 192 (SAMU).</span>
    </footer>
  );
}

export default function PaginaInicial() {
  const planos = useDados(() => api.get<Plano[]>("/api/planos"));
  useEffect(() => { document.title = "Fevira – saúde particular por assinatura"; }, []);
  return (
    <>
      <TopoPublico />
      <main>
        <section className="secao heroi">
          <div>
            <h1>Hospitais e clínicas particulares por uma mensalidade que cabe no bolso.</h1>
            <p className="lead">
              Escolha um plano, receba a carteirinha digital na hora e use a rede credenciada sem carência,
              sem fidelidade e sem papelada. Mude de plano quando quiser.
            </p>
            <div className="linha-acoes">
              <Link className="btn btn-destaque" to="/cadastro">Escolher meu plano</Link>
              <Link className="btn btn-secundario" to="/rede">Ver unidades perto de mim</Link>
            </div>
            <p className="texto-pequeno texto-fraco" style={{ marginTop: "1rem" }}>
              A partir de {planos.dados ? new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(planos.dados[0]?.preco_mensal ?? 0) : "R$ 269,70"} por mês.
              Para empresas, desconto de até 15% por colaborador.
            </p>
          </div>
          <div className="pilha-cartao" aria-hidden="true">
            <CartaoFevira nivel={1} numero="FEV0000000000101" titular="Ana Beatriz Costa" plano="Básico" validade="12/2026" />
            <CartaoFevira nivel={2} numero="FEV0000000000102" titular="João Pedro Santos" plano="Intermediário" validade="12/2026" />
            <CartaoFevira nivel={3} numero="FEV0000000000103" titular="Maria Eduarda Silva" plano="Premium" validade="12/2026" />
          </div>
        </section>

        <section className="secao">
          <h2>Como funciona</h2>
          <div className="passos" style={{ marginTop: "1.2rem" }}>
            <div className="passo"><h3>Crie sua conta</h3><p>Informe seus dados e conte um pouco sobre como você usa serviços de saúde. Nossa IA indica o plano ideal.</p></div>
            <div className="passo"><h3>Pague e ative</h3><p>Cartão ou PIX. O plano é ativado assim que o pagamento é confirmado, sem carência.</p></div>
            <div className="passo"><h3>Agende pela rede</h3><p>Busque por especialidade e distância, veja avaliações reais e marque consultas e exames.</p></div>
            <div className="passo"><h3>Mostre a carteirinha</h3><p>Na recepção, apresente o QR Code da carteirinha digital. O atendimento fica no seu histórico.</p></div>
          </div>
        </section>

        <section className="secao" id="planos">
          <h2>Planos</h2>
          <p className="texto-fraco">Cada plano libera um nível da rede credenciada. As cores identificam o nível em todo o aplicativo.</p>
          {planos.dados && <ListaPlanos planos={planos.dados} acao={(p) => (
            <Link className="btn btn-primario btn-bloco" to={`/cadastro?plano=${p.slug}`}>Assinar o {p.nome}</Link>
          )} />}
        </section>

        <section className="faixa">
          <div className="secao grade grade-2">
            <div>
              <h2>Para empresas</h2>
              <p>Ofereça saúde particular aos colaboradores com fatura única, gestão online e desconto por volume:
                10% a partir de 10 colaboradores e 15% a partir de 50.</p>
              <Link className="btn btn-destaque" to="/cadastro?tipo=empresa">Cadastrar minha empresa</Link>
            </div>
            <div>
              <h2>Para hospitais e clínicas</h2>
              <p>Receba novos pacientes, gerencie a agenda e valide a carteirinha digital em segundos. Entre em contato
                com nossa equipe de credenciamento pelo e-mail credenciamento@fevira.com.br.</p>
            </div>
          </div>
        </section>
      </main>
      <RodapePublico />
    </>
  );
}
