import { useEffect } from "react";
import { RodapePublico, TopoPublico } from "./Inicio";

export default function Privacidade() {
  useEffect(() => { document.title = "Privacidade e LGPD – Fevira"; }, []);
  return (
    <>
      <TopoPublico />
      <main className="secao" style={{ maxWidth: 760 }}>
        <h1>Privacidade e proteção de dados</h1>
        <p>O Fevira trata dados pessoais conforme a Lei Geral de Proteção de Dados (Lei nº 13.709/2018).</p>
        <h2>Quais dados coletamos</h2>
        <p>Nome, e-mail, CPF, data de nascimento, telefone e cidade, para identificar você na rede credenciada; e,
          de forma opcional, informações de saúde que você escolher informar (frequência de uso, condições crônicas,
          especialidades de interesse e orçamento), usadas somente para personalizar as recomendações.</p>
        <h2>Como protegemos</h2>
        <ul>
          <li>O CPF é armazenado criptografado e exibido apenas de forma parcial.</li>
          <li>Senhas são guardadas com hash bcrypt; ninguém da equipe tem acesso a elas.</li>
          <li>Dados de cartão nunca são armazenados: guardamos apenas o token do gateway, a bandeira e os 4 últimos dígitos.</li>
          <li>As operações importantes ficam registradas em log de auditoria.</li>
          <li>As unidades parceiras só veem os dados necessários para o atendimento.</li>
        </ul>
        <h2>Seus direitos</h2>
        <p>Em <strong>Meu perfil</strong> você pode baixar todos os seus dados em formato aberto (JSON), corrigir suas
          informações e excluir sua conta. Na exclusão, os dados pessoais são anonimizados e os registros financeiros
          mínimos são mantidos apenas pelo prazo exigido em lei.</p>
        <h2>Contato</h2>
        <p>Encarregado de dados (DPO): privacidade@fevira.com.br</p>
      </main>
      <RodapePublico />
    </>
  );
}
