import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { Component, ElementRef, afterNextRender, computed, inject, signal, viewChild } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { paraCentavos } from '../../core/notas';
import { ProdutoLinha, ProdutosService } from '../../core/produtos';
import { EstoqueService, FORMAS_VENDA, FormaPagamento, NOME_FORMA, PixService, VendaSaida, VendasService } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { Escolha, Opcao } from '../../shared/escolha';

interface Linha {
  produto: ProdutoLinha;
  quantidade: number;
}

/**
 * P7 — Venda rápida com leitor de código de barras.
 * Leitores USB em modo teclado (HID) "digitam" o código no campo em foco e terminam com Enter
 * (fonte: guias de revendedores; o manual do seu modelo não foi verificado).
 */
@Component({
  selector: 'app-venda',
  imports: [RouterLink, Icon, DatePipe, NgTemplateOutlet, Escolha, Opcao],
  templateUrl: './venda.html',
  styles: `
    .scan { height: 64px; border: 2px solid var(--accent); border-radius: var(--r-card); background: var(--surface); display: flex; align-items: center; gap: 14px; padding: 0 18px; box-shadow: 0 0 0 4px var(--accent-ring); font-size: 17px; }
    .scan input { border: 0; outline: 0; flex: 1; font: inherit; }
    .qty { display: inline-flex; align-items: center; border: 1px solid var(--line); border-radius: var(--r); }
    .qty button { width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; background: none; border: 0; font: inherit; cursor: pointer; }
    .qty input { width: 52px; height: 30px; border: 0; border-left: 1px solid var(--line); border-right: 1px solid var(--line); text-align: center; font: inherit; font-weight: 600; }
    .foot { position: sticky; bottom: 0; background: var(--stamp); color: var(--surface); border-radius: var(--r-card); padding: 20px 24px; display: flex; align-items: center; gap: 24px; border-top: 2px dashed var(--stamp-text); flex-wrap: wrap; }
    .foot .soft { color: var(--stamp-text); }
    .foot .corn { color: var(--corn); }
    .total { font-family: var(--font-display); font-size: 46px; line-height: 46px; font-weight: 700; white-space: nowrap; color: var(--corn); }
    .on-dark { background: transparent; color: var(--surface); border-color: rgba(255, 255, 255, .35); }
    .on-dark:hover { background: rgba(255, 255, 255, .08); border-color: var(--surface); }
    .corn-btn { background: var(--corn); color: var(--stamp); border-color: var(--corn); }
    .corn-btn:hover { background: var(--surface); border-color: var(--surface); }
    .pay { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .pay button { padding: 12px; font: inherit; cursor: pointer; }
    .link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }
    .resultados { max-height: 260px; overflow: auto; }
    .estornada { text-decoration: line-through; color: var(--muted); }
    .pix { display: flex; gap: 16px; align-items: center; }
    .pix img { flex: none; border: 1px solid var(--line); border-radius: var(--r); }
    .pix code { word-break: break-all; font-size: 11px; color: var(--muted); max-height: 3.6em; overflow: hidden; }
  `,
})
export class Venda {
  private readonly api = inject(VendasService);
  private readonly produtos = inject(ProdutosService);
  private readonly estoque = inject(EstoqueService);
  private readonly pix = inject(PixService);
  protected readonly reais = reais;
  protected readonly formas = FORMAS_VENDA;
  protected readonly nomeForma = NOME_FORMA;

  private readonly campo = viewChild<ElementRef<HTMLInputElement>>('leitor');

  readonly linhas = signal<Linha[]>([]);
  readonly destaque = signal<number | null>(null);
  readonly naoEncontrado = signal<string | null>(null);
  readonly buscando = signal(false);
  readonly busca = signal('');
  readonly confirmando = signal(false);
  readonly forma = signal<FormaPagamento | null>(null);
  readonly parcelas = signal(1);
  protected readonly opcoesParcelas = Array.from({ length: 12 }, (_, i) => i + 1);
  readonly observacao = signal('');
  /** "Venda só com valor": o modal aberto e o valor digitado. */
  readonly soValor = signal(false);
  readonly valorSo = signal('');
  readonly enviando = signal(false);
  readonly erro = signal<string | null>(null);
  readonly registrada = signal<VendaSaida | null>(null);
  readonly estornando = signal<VendaSaida | null>(null);

  readonly config = rxResource({ stream: () => this.estoque.config() });
  readonly hoje = rxResource({ stream: () => this.api.hoje() });
  readonly resultados = rxResource({
    params: () => (this.buscando() && this.busca().trim().length >= 2 ? this.busca().trim() : undefined),
    stream: ({ params }) => this.produtos.listar({ q: params, por_pagina: 8 }),
  });

  readonly total = computed(() => this.linhas().reduce((s, l) => s + Math.round(l.quantidade * l.produto.preco_venda), 0));
  readonly qtdItens = computed(() => this.linhas().reduce((s, l) => s + l.quantidade, 0));
  readonly totalHoje = computed(() =>
    (this.hoje.value()?.itens ?? []).filter((v) => !v.estornada_em).reduce((s, v) => s + v.total, 0),
  );
  readonly semSaldo = computed(() =>
    this.config.value()?.permitir_saldo_negativo ? [] : this.linhas().filter((l) => l.quantidade > l.produto.estoque_atual),
  );
  readonly podeConfirmar = computed(() => this.linhas().length > 0 && this.semSaldo().length === 0);
  readonly pedeForma = computed(() => this.config.value()?.pedir_forma_pagamento ?? true);
  /** Valor do QR code do Pix (centavos): o total da venda ou o valor digitado em "Venda só com valor". */
  readonly valorPix = computed(() => {
    if (!this.pedeForma() || this.forma() !== 'PIX') return 0;
    if (this.soValor()) return paraCentavos(this.valorSo()) ?? 0;
    return this.confirmando() ? this.total() : 0;
  });
  readonly cobranca = rxResource({
    params: () => (this.valorPix() > 0 ? this.valorPix() : undefined),
    stream: ({ params }) => this.pix.cobranca(params),
  });
  /** 404 = Pix ainda não configurado; aí o modal mostra o atalho para a configuração. */
  readonly pixSemConfig = computed(() => (this.cobranca.error() as { status?: number } | undefined)?.status === 404);
  readonly copiado = signal(false);

  constructor() {
    afterNextRender(() => this.focar());
  }

  focar(): void {
    if (!this.confirmando() && !this.soValor() && !this.buscando()) this.campo()?.nativeElement.focus();
  }

  /** Enter do leitor: soma 1 se já está na lista; senão busca pelo código. */
  ler(input: HTMLInputElement): void {
    const codigo = input.value.trim();
    input.value = '';
    if (!codigo) return;
    const existente = this.linhas().find((l) => l.produto.codigo_barras === codigo);
    if (existente) {
      this.adicionar(existente.produto);
      return;
    }
    this.api.porCodigo(codigo).subscribe({
      next: (p) => {
        this.naoEncontrado.set(null);
        this.adicionar(p);
      },
      error: () => this.naoEncontrado.set(codigo),
    });
  }

  adicionar(p: ProdutoLinha): void {
    this.registrada.set(null);
    this.linhas.update((ls) => {
      const i = ls.findIndex((l) => l.produto.id === p.id);
      if (i < 0) return [{ produto: p, quantidade: 1 }, ...ls];
      const copia = [...ls];
      copia[i] = { ...copia[i], quantidade: copia[i].quantidade + 1 };
      return copia;
    });
    this.destaque.set(p.id);
    setTimeout(() => {
      if (this.destaque() === p.id) this.destaque.set(null);
    }, 1500);
  }

  /** Clicar no produto achado soma 1; clicar de novo soma mais 1. A busca fica aberta até "Fechar". */
  escolherDaBusca(p: ProdutoLinha): void {
    this.adicionar(p);
  }

  naVenda(id: number): number {
    return this.linhas().find((l) => l.produto.id === id)?.quantidade ?? 0;
  }

  mudarQtd(id: number, qtd: number): void {
    if (!(qtd > 0)) {
      this.remover(id);
      return;
    }
    this.linhas.update((ls) => ls.map((l) => (l.produto.id === id ? { ...l, quantidade: Math.round(qtd * 1000) / 1000 } : l)));
  }

  remover(id: number): void {
    this.linhas.update((ls) => ls.filter((l) => l.produto.id !== id));
    this.focar();
  }

  limpar(): void {
    this.linhas.set([]);
    this.naoEncontrado.set(null);
    this.focar();
  }

  copiarPix(texto: string): void {
    navigator.clipboard.writeText(texto).then(() => {
      this.copiado.set(true);
      setTimeout(() => this.copiado.set(false), 2000);
    });
  }

  abrirConfirmacao(): void {
    this.forma.set(null);
    this.parcelas.set(1);
    this.observacao.set('');
    this.erro.set(null);
    this.confirmando.set(true);
  }

  fecharConfirmacao(): void {
    this.confirmando.set(false);
    this.soValor.set(false);
    this.focar();
  }

  abrirSoValor(): void {
    this.abrirConfirmacao();
    this.confirmando.set(false);
    this.valorSo.set('');
    this.soValor.set(true);
  }

  private parcelasEscolhidas(): number | null {
    return this.pedeForma() && this.forma() === 'CREDITO' ? this.parcelas() : null;
  }

  confirmarSoValor(): void {
    const valor = paraCentavos(this.valorSo());
    if (!valor || valor <= 0) {
      this.erro.set('Digite o valor da venda.');
      return;
    }
    if (this.pedeForma() && !this.forma()) return;
    this.enviando.set(true);
    this.erro.set(null);
    this.api
      .venderSoValor({ valor, forma_pagamento: this.pedeForma() ? this.forma() : null, parcelas: this.parcelasEscolhidas(), observacao: this.observacao().trim() || null })
      .subscribe({
        next: (v) => {
          this.enviando.set(false);
          this.soValor.set(false);
          this.registrada.set(v);
          this.hoje.reload();
          this.focar();
        },
        error: (e) => {
          this.enviando.set(false);
          this.erro.set(mensagemDeErro(e, 'Não foi possível registrar. Nada foi gravado.'));
        },
      });
  }

  confirmar(): void {
    if (this.pedeForma() && !this.forma()) return;
    this.enviando.set(true);
    this.erro.set(null);
    this.api
      .vender({
        itens: this.linhas().map((l) => ({ produto_id: l.produto.id, quantidade: l.quantidade })),
        forma_pagamento: this.pedeForma() ? this.forma() : null,
        parcelas: this.parcelasEscolhidas(),
        observacao: this.observacao().trim() || null,
      })
      .subscribe({
        next: (v) => {
          this.enviando.set(false);
          this.confirmando.set(false);
          this.linhas.set([]);
          this.registrada.set(v);
          this.hoje.reload();
          this.focar();
        },
        error: (e) => {
          this.enviando.set(false);
          this.erro.set(mensagemDeErro(e, 'Não foi possível registrar. Nada foi gravado.'));
        },
      });
  }

  estornar(v: VendaSaida, motivo: string): void {
    this.api.estornar(v.id, motivo.trim() || null).subscribe({
      next: () => {
        this.estornando.set(null);
        if (this.registrada()?.id === v.id) this.registrada.set(null);
        this.hoje.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
