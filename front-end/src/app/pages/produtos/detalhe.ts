import { DatePipe } from '@angular/common';
import { Component, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { reais } from '../../core/api';
import { mascarar, textoDecimal } from '../../core/mascaras';
import { numeroNota } from '../../core/notas';
import { ProdutosService } from '../../core/produtos';
import { NOME_MOVIMENTO, TipoMovimento } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { Total } from '../../shared/total';
import { hojeIso, somarDias } from '../financeiro/contas';

const NOME_MARGEM: Record<string, string> = { INDIVIDUAL: 'Individual', NOTA: 'Da nota', GLOBAL: 'Global' };
const NOME_ORIGEM_PRECO: Record<string, string> = { CADASTRO: 'Cadastro', MANUAL: 'Manual', NOTA: 'Nota' };

/** P2 — Detalhe do produto. `estado` = aba aberta: undefined (Geral) | 'estoque' | 'precos' | 'fornecedores'. */
@Component({
  selector: 'app-produto-detalhe',
  imports: [RouterLink, Icon, DatePipe, Total],
  templateUrl: './detalhe.html',
})
export class ProdutoDetalhe {
  private readonly api = inject(ProdutosService);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly numeroNota = numeroNota;
  protected readonly mascarar = mascarar;
  protected readonly nomeMargem = NOME_MARGEM;
  protected readonly nomeOrigem = NOME_ORIGEM_PRECO;

  readonly estado = input<string>();
  readonly id = input<string>();

  readonly produto = rxResource({
    params: () => Number(this.id()) || undefined,
    stream: ({ params }) => this.api.detalhe(params),
  });
  readonly precos = rxResource({ stream: () => this.api.margemGlobal() });

  protected readonly abs = Math.abs;
  /** Início do período do total "Saídas nos últimos 30 dias" (filtro de Movimentações). */
  protected readonly desde30 = somarDias(hojeIso(), -30);

  nomeMovimento(tipo: string): string {
    return NOME_MOVIMENTO[tipo as TipoMovimento] ?? tipo;
  }

  custo(valor: number | null): string {
    return valor == null ? '—' : reais(Math.round(valor * 100));
  }
}
