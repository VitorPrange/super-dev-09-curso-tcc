import { formatDate, NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Params, RouterLink } from '@angular/router';
import { Inicio as DadosInicio, InicioService } from '../../core/acompanhamento';
import { reais } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { NOME_ESTADO, numeroNota } from '../../core/notas';
import { TestesService } from '../../core/testes';
import { Icon } from '../../shared/icon';
import { Total } from '../../shared/total';
import { PrimeiroAcesso } from './primeiro-acesso';

interface Pendencia {
  assunto: 'notas' | 'contas' | 'estoque';
  icone: string;
  tom: 'acc' | 'amb' | 'red';
  titulo: string;
  texto: string;
  acao: string;
  link: string;
  filtro?: Params;
}

const contar = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;

/** O que precisa de atenção hoje, do mais urgente para o menos. Só entra o que tem quantidade. */
function pendencias(d: DadosInicio): Pendencia[] {
  const c = d.cartoes;
  const lista: (Pendencia | false)[] = [
    c.contas_atrasadas > 0 && {
      assunto: 'contas', icone: 'alert', tom: 'red', titulo: contar(c.contas_atrasadas, 'conta atrasada', 'contas atrasadas'),
      texto: 'Já passou do vencimento.', acao: 'Ver contas', link: '/financeiro/contas', filtro: { ver: 'atrasadas' },
    },
    c.manifestacoes_pendentes > 0 && {
      assunto: 'notas', icone: 'clock', tom: 'amb', titulo: contar(c.manifestacoes_pendentes, 'manifestação final pendente', 'manifestações finais pendentes'),
      texto: c.manifestacao_prazo ? `Prazo mais próximo: ${formatDate(c.manifestacao_prazo, 'dd/MM/yyyy', 'pt-BR')}.` : 'Responda à SEFAZ dentro do prazo.',
      acao: 'Manifestar', link: '/notas', filtro: { manifestacao_pendente: true },
    },
    c.notas_novas > 0 && {
      assunto: 'notas', icone: 'file', tom: 'acc', titulo: contar(c.notas_novas, 'nota para analisar', 'notas para analisar'),
      texto: d.ultima_nota ? `A mais recente: NF-e ${numeroNota(d.ultima_nota.numero)}, ${d.ultima_nota.fornecedor_nome ?? 'sem fornecedor'}.` : 'Nada muda no estoque sem você confirmar.',
      acao: 'Analisar', link: '/notas', filtro: { pendentes: true },
    },
    c.contas_7_dias > 0 && {
      assunto: 'contas', icone: 'calendar', tom: 'acc', titulo: contar(c.contas_7_dias, 'conta vence em 7 dias', 'contas vencem em 7 dias'),
      texto: `${reais(c.contas_7_dias_valor)} no total.`, acao: 'Ver contas', link: '/financeiro/contas', filtro: { ver: '7dias' },
    },
    c.baixo_estoque > 0 && {
      assunto: 'estoque', icone: 'package', tom: 'amb', titulo: contar(c.baixo_estoque, 'produto com estoque baixo', 'produtos com estoque baixo'),
      texto: d.atencao_estoque.slice(0, 2).map((p) => p.nome).join(', ') + (c.baixo_estoque > 2 ? ` e mais ${c.baixo_estoque - 2}.` : '.'),
      acao: 'Conferir', link: '/produtos/baixo-estoque',
    },
    c.etiquetas_pendentes > 0 && {
      assunto: 'notas', icone: 'tag', tom: 'acc', titulo: contar(c.etiquetas_pendentes, 'nota com etiquetas para trocar', 'notas com etiquetas para trocar'),
      texto: 'O preço mudou no sistema, falta trocar na loja.', acao: 'Ver etiquetas', link: '/notas', filtro: { estado: 'APLICADA' },
    },
  ];
  return lista.filter((p) => p !== false);
}

/**
 * Início (4.1): o que pede atenção hoje. Sem produtos nem notas vira o Primeiro acesso (X2).
 * Quatro versões em teste, escolhidas em Configurações > Testes; todas mostram as mesmas pendências.
 */
@Component({
  selector: 'app-inicio',
  imports: [RouterLink, Icon, NgTemplateOutlet, PrimeiroAcesso, Total],
  templateUrl: './inicio.html',
  styles: `
    .linha { display: flex; align-items: center; gap: 16px; padding: 14px 0; border-top: 1px solid var(--line); }
    .linha:first-child { border-top: 0; }
    .linha .btn { min-width: 128px; }
    .linha.produto { padding: 10px 0; justify-content: space-between; }
    .linha.produto .small { flex: none; }
    .linha.produto:hover .strong { color: var(--accent); }
    .assuntos { gap: 36px; }
    .metades { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 40px; align-items: start; }
    .atalhos { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .atalho { display: flex; align-items: center; gap: 12px; min-height: 64px; padding: 12px 18px; border: 1px solid var(--line-strong); border-radius: var(--r-card); font-weight: 600; }
    .atalho:hover { border-color: var(--accent); background: var(--tint); }
    .atalho.principal { grid-column: 1 / -1; min-height: 120px; padding: 20px 24px; gap: 20px; background: var(--accent); border-color: var(--accent); color: var(--surface); }
    .atalho.principal:hover { background: var(--accent-strong); }
    .atalho.principal h2 { font-size: 30px; line-height: 34px; }
    .atalho.principal p { font-weight: 400; }
    .cupom h2 { margin-bottom: 14px; }
    .cupom .linha { border-top: 1px dashed var(--line-strong); }
  `,
})
export class Inicio {
  private readonly api = inject(InicioService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEstado = NOME_ESTADO;

  readonly versao = inject(TestesService).versaoInicio;
  readonly dados = rxResource({ stream: () => this.api.inicio() });
  /** value() estoura quando a busca deu erro; aqui vira undefined e a tela mostra o aviso. */
  readonly d = computed(() => (this.dados.hasValue() ? this.dados.value() : undefined));

  readonly pendencias = computed(() => {
    const d = this.d();
    return d ? pendencias(d) : [];
  });
  readonly resumo = computed(() => {
    const n = this.pendencias().length;
    return n ? `${contar(n, 'assunto pede', 'assuntos pedem')} sua atenção hoje.` : 'Tudo em dia. Nada pendente hoje.';
  });
  /** Versão "Por assunto": uma coluna para cada. */
  readonly assuntos = computed(() => {
    const doAssunto = (a: Pendencia['assunto']) => this.pendencias().filter((p) => p.assunto === a);
    return [
      { nome: 'Notas fiscais', icone: 'file', vazio: 'Nenhuma nota esperando você.', todas: 'Ver todas as notas', link: '/notas', itens: doAssunto('notas') },
      { nome: 'Contas a pagar', icone: 'wallet', vazio: 'Nenhuma conta vence nos próximos 7 dias.', todas: 'Ver todas as contas', link: '/financeiro/contas', itens: doAssunto('contas') },
      { nome: 'Estoque', icone: 'package', vazio: 'Nenhum produto abaixo do mínimo.', todas: 'Ver todos os produtos', link: '/produtos', itens: doAssunto('estoque') },
    ];
  });

  /** Link do botão principal conforme o estado da nota. */
  linkNota(id: number, estado: string): (string | number)[] {
    if (estado === 'AGUARDANDO_CIENCIA') return ['/notas', id];
    return ['/notas', id, 'itens'];
  }
}
