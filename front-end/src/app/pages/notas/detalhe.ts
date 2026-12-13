import { DOCUMENT, DatePipe } from '@angular/common';
import { Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router, RouterLink } from '@angular/router';
import { of } from 'rxjs';
import { PosNotaService } from '../../core/acompanhamento';
import { mensagemDeErro, reais } from '../../core/api';
import { textoDecimal } from '../../core/mascaras';
import { NOME_ESTADO, NotasService, RevisaoService, numeroNota } from '../../core/notas';
import { arredondarQuantidade } from '../../core/vendas';
import { Icon } from '../../shared/icon';

type Aba = 'itens' | 'estoque' | 'financeiro' | 'tempo';

const NOME_DECISAO: Record<string, string> = {
  CADASTRAR: 'Cadastrado',
  VINCULAR: 'Vinculado',
  NAO_CADASTRAR: 'Não cadastrado',
  ATUALIZAR: 'Preço atualizado',
  MANTER: 'Mantido',
};

const NOME_MANIFESTACAO: Record<string, string> = {
  SEM: 'Sem manifestação',
  CIENCIA: 'Ciência dada — final pendente',
  CONFIRMADA: 'Operação confirmada',
  DESCONHECIDA: 'Operação desconhecida',
  NAO_REALIZADA: 'Operação não realizada',
};

const ERRO: Record<string, string> = {
  NAO_XML: 'O arquivo não é um XML válido',
  NAO_NFE: 'Este arquivo não parece ser uma NF-e',
  SEM_ITENS: 'A nota não tem itens',
  DUPLICADA: 'Esta nota já foi importada',
};

/** N4 — Detalhe da nota (somente leitura) e N6 — nota com erro. */
@Component({
  selector: 'app-nota-detalhe',
  imports: [RouterLink, Icon, DatePipe],
  templateUrl: './detalhe.html',
})
export class NotaDetalhe {
  private readonly revisao = inject(RevisaoService);
  private readonly notas = inject(NotasService);
  private readonly pos = inject(PosNotaService);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  protected readonly reais = reais;
  protected readonly textoDecimal = textoDecimal;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEstado = NOME_ESTADO;
  protected readonly nomeDecisao = NOME_DECISAO;
  protected readonly nomeManifestacao = NOME_MANIFESTACAO;
  protected readonly nomeErro = ERRO;

  readonly id = input.required<string>();
  readonly estado = input<string>();
  readonly notaId = computed(() => Number(this.id()));
  readonly aba = signal<Aba>('itens');
  readonly copiado = signal(false);
  readonly erro = signal<string | null>(null);
  readonly aviso = signal<string | null>(null);
  readonly desfazendo = signal(false);
  readonly ocupado = signal(false);
  readonly previa = rxResource({
    params: () => (this.desfazendo() ? this.notaId() : undefined),
    stream: ({ params }) => this.pos.previaDesfazer(params),
  });

  readonly nota = rxResource({ params: () => this.notaId(), stream: ({ params }) => this.revisao.nota(params) });
  private readonly temDecisao = computed(() => {
    const e = this.nota.value()?.estado;
    return e === 'APLICADA' || e === 'CONCLUIDA' || e === 'REJEITADA';
  });
  readonly decisoes = rxResource({
    params: () => (this.temDecisao() ? this.notaId() : undefined),
    stream: ({ params }) => this.pos.decisoes(params),
  });
  readonly estoque = rxResource({
    params: () => (this.temDecisao() ? this.notaId() : undefined),
    stream: ({ params }) => this.pos.estoque(params),
  });
  readonly tempo = rxResource({
    params: () => (this.nota.value() && this.nota.value()?.estado !== 'COM_ERRO' ? this.notaId() : undefined),
    stream: ({ params }) => (params ? this.pos.linhaDoTempo(params) : of([])),
  });

  readonly totalEntrada = computed(() => arredondarQuantidade((this.estoque.value() ?? []).reduce((s, m) => s + m.quantidade, 0)));
  readonly chaveFormatada = computed(() => (this.nota.value()?.chave ?? '').replace(/(\d{4})(?=\d)/g, '$1 '));
  readonly proximo = computed(() => {
    const n = this.nota.value();
    if (!n) return null;
    if (n.estado === 'AGUARDANDO_APROVACAO' || n.estado === 'RASCUNHO') return { texto: 'Analisar nota', link: ['/notas', n.id, 'itens'] };
    if (n.estado === 'APLICADA') return { texto: 'Atualizar etiquetas', link: ['/notas', n.id, 'etiquetas', 'pendentes'] };
    return null;
  });

  copiar(): void {
    const chave = this.nota.value()?.chave;
    const clip = this.document.defaultView?.navigator.clipboard;
    if (!chave || !clip) return;
    clip.writeText(chave).then(() => this.copiado.set(true));
  }

  baixarXml(): void {
    const n = this.nota.value();
    if (!n) return;
    this.pos.baixarXml(n.id).subscribe({
      next: (blob) => {
        const a = this.document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = n.chave ? `NFe${n.chave}.xml` : `nota-${n.id}.xml`;
        a.click();
        URL.revokeObjectURL(a.href);
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  abrirDesfazer(): void {
    this.erro.set(null);
    this.aviso.set(null);
    this.desfazendo.set(true);
    this.previa.reload();
  }

  desfazer(): void {
    const qtd = this.previa.value()?.total_pode ?? 0;
    this.ocupado.set(true);
    this.pos.desfazerPrecos(this.notaId()).subscribe({
      next: () => {
        this.ocupado.set(false);
        this.desfazendo.set(false);
        this.aviso.set(`${qtd} preço(s) voltaram ao valor de antes da nota. Lembre de trocar as etiquetas na prateleira.`);
        this.decisoes.reload();
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }

  descartar(): void {
    this.notas.descartar(this.notaId()).subscribe({
      next: () => this.router.navigate(['/notas']),
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
