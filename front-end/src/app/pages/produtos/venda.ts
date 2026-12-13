import { DatePipe, NgTemplateOutlet } from '@angular/common';
import { Component, ElementRef, Injector, afterNextRender, computed, inject, input, linkedSignal, signal, viewChild } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { mensagemDeErro, reais } from '../../core/api';
import { paraCentavos } from '../../core/notas';
import { ProdutoLinha, ProdutosService } from '../../core/produtos';
import { EstoqueService, FORMAS_VENDA, FormaPagamento, NOME_DOCUMENTO, NOME_FORMA, PixService, VendaSaida, VendasService, subtotal } from '../../core/vendas';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';

interface Linha {
  produto: ProdutoLinha;
  quantidade: number;
}

/** 3 casas, como no estoque: soma de pesos não vira 1,5279999. */
function arredondar(quantidade: number): number {
  return Math.round(quantidade * 1000) / 1000;
}

/**
 * P7 — Venda rápida com leitor de código de barras.
 * Leitores USB em modo teclado (HID) "digitam" o código no campo em foco e terminam com Enter
 * (fonte: guias de revendedores; o manual do seu modelo não foi verificado).
 * À esquerda passa-se o produto e recebe-se; à direita a venda se monta como um cupom, com o total parado em cima.
 * A etiqueta de peso da balança também passa no leitor: o servidor acha o produto e devolve o peso.
 * O mesmo campo busca pelo nome: só números = código de barras (vale no Enter); com alguma letra = nome.
 */
@Component({
  selector: 'app-venda',
  imports: [RouterLink, Icon, DatePipe, NgTemplateOutlet, Escolha, Opcao, CampoMascara],
  templateUrl: './venda.html',
  styles: `
    .scan { height: 64px; border: 2px solid var(--accent); border-radius: var(--r-card); background: var(--surface); display: flex; align-items: center; gap: 14px; padding: 0 18px; box-shadow: 0 0 0 4px var(--accent-ring); font-size: 17px; }
    .scan input { border: 0; outline: 0; flex: 1; font: inherit; }
    .qty { display: inline-flex; align-items: center; border: 1px solid var(--line); border-radius: var(--r); }
    .qty button { width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; background: none; border: 0; font: inherit; cursor: pointer; }
    .qty input { width: 52px; height: 30px; border: 0; border-left: 1px solid var(--line); border-right: 1px solid var(--line); text-align: center; font: inherit; font-weight: 600; }
    .total { font-family: var(--font-display); font-size: 46px; line-height: 46px; font-weight: 700; white-space: nowrap; }
    .pay { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
    .pay button { padding: 12px; font: inherit; cursor: pointer; }
    .metades { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 40px; align-items: start; }
    /* Cabe na janela: o que passar disso rola aqui dentro, e a página fica parada. */
    .itens { position: relative; max-height: max(220px, calc(100vh - 490px)); overflow-y: auto; overscroll-behavior: contain; scrollbar-width: thin; }
    .item-cupom { display: flex; flex-direction: column; gap: 8px; padding: 12px 8px; border-top: 1px dashed var(--line-strong); }
    .item-cupom.flash { background: var(--accent-soft); }
    .qty { background: var(--surface); }
    .venda-hoje { border-top: 1px solid var(--line); padding: 10px 0; }
    .link { background: none; border: 0; font: inherit; cursor: pointer; padding: 0; }
    .leitor { position: relative; }
    .resultados { position: absolute; top: calc(100% + 8px); left: 0; right: 0; z-index: 10; max-height: 340px; overflow: auto; }
    .resultados .item { width: 100%; background: none; border: 0; font: inherit; }
    .resultados button.item { cursor: pointer; }
    .resultados .item.ativo { background: var(--field); }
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
  protected readonly subtotal = subtotal;
  protected readonly formas = FORMAS_VENDA;
  protected readonly nomeForma = NOME_FORMA;
  protected readonly nomeDocumento = NOME_DOCUMENTO;

  /** ?vendas=hoje (Financeiro e detalhe do produto): abre a lista de vendas de hoje. */
  readonly vendas = input<string>();
  private readonly itens = viewChild<ElementRef<HTMLElement>>('itens');
  private readonly injector = inject(Injector);
  private readonly campo = viewChild<ElementRef<HTMLInputElement>>('leitor');

  readonly linhas = signal<Linha[]>([]);
  readonly destaque = signal<number | null>(null);
  readonly naoEncontrado = signal<string | null>(null);
  /** Etiqueta da balança que não deu para usar: produto sem código na balança ou preço que não bate. */
  readonly avisoEtiqueta = signal<{ texto: string; semProduto: boolean } | null>(null);
  /** O que está escrito no campo do leitor. */
  readonly busca = signal('');
  readonly focado = signal(false);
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
  /** Janela com as vendas de hoje, para estornar. */
  readonly vendasHoje = linkedSignal(() => this.vendas() === 'hoje');
  readonly hoje = rxResource({ params: () => this.vendasHoje() || undefined, stream: () => this.api.hoje() });
  /** Código de barras só tem números; com letra é busca pelo nome. */
  private readonly porNome = computed(() => /\p{L}/u.test(this.busca()));
  readonly pesquisando = computed(() => this.porNome() && this.busca().trim().length >= 2);
  readonly resultados = rxResource({
    params: () => (this.pesquisando() ? this.busca().trim() : undefined),
    stream: ({ params }) => this.produtos.listar({ q: params, por_pagina: 8 }),
  });
  readonly achados = computed(() => (this.resultados.hasValue() ? this.resultados.value().itens : []));
  readonly textoSemResultado = computed(() =>
    this.resultados.isLoading() ? 'Buscando…'
    : this.resultados.error() ? 'Não foi possível buscar. Tente de novo.'
    : 'Nenhum produto encontrado.',
  );
  readonly listaAberta = computed(() => this.focado() && this.pesquisando());
  /** Resultado que o Enter escolhe; volta ao primeiro a cada busca nova. */
  readonly ativo = linkedSignal({ source: this.achados, computation: () => 0 });

  readonly total = computed(() => this.linhas().reduce((s, l) => s + subtotal(l.quantidade, l.produto.preco_venda), 0));
  readonly qtdItens = computed(() => arredondar(this.linhas().reduce((s, l) => s + l.quantidade, 0)));
  readonly semSaldo = computed(() => this.linhas().filter((l) => this.falta(l)));
  readonly podeConfirmar = computed(() => this.linhas().length > 0 && this.semSaldo().length === 0);
  readonly pedeForma = computed(() => this.config.value()?.pedir_forma_pagamento ?? true);
  /** Valor do QR code do Pix (centavos): o total da venda ou o valor digitado em "Venda só com valor". */
  readonly valorPix = computed(() => {
    if (!this.pedeForma() || this.forma() !== 'PIX') return 0;
    if (this.soValor()) return paraCentavos(this.valorSo()) ?? 0;
    return this.total();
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

  /** O clique devolve o foco ao leitor: ainda dá para passar produtos depois de escolher a forma. */
  escolherForma(f: FormaPagamento, e: MouseEvent): void {
    this.forma.set(f);
    if (e.detail > 0) this.focar(); // detail 0 = teclado: o foco fica onde está
  }

  falta(l: Linha): boolean {
    return !this.config.value()?.permitir_saldo_negativo && l.quantidade > l.produto.estoque_atual;
  }

  fecharVendasHoje(): void {
    this.vendasHoje.set(false);
    this.focar();
  }

  fecharEstorno(): void {
    this.estornando.set(null);
    this.erro.set(null);
  }

  focar(): void {
    if (!this.soValor()) this.campo()?.nativeElement.focus();
  }

  tecla(e: KeyboardEvent, input: HTMLInputElement): void {
    const n = this.achados().length;
    if (e.key === 'Enter') {
      e.preventDefault();
      if (!this.porNome()) this.ler(input);
      else if (this.pesquisando() && n && !this.resultados.isLoading()) this.escolherDaBusca(this.achados()[this.ativo()]);
    } else if (e.key === 'Escape') {
      this.busca.set('');
    } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && this.pesquisando() && n) {
      e.preventDefault();
      this.ativo.set((this.ativo() + (e.key === 'ArrowDown' ? 1 : n - 1)) % n);
      document.getElementById(`resultado-${this.ativo()}`)?.scrollIntoView({ block: 'nearest' });
    }
  }

  /** Enter do leitor: soma 1 se já está na lista; senão busca pelo código (a etiqueta da balança soma o peso). */
  ler(input: HTMLInputElement): void {
    const codigo = input.value.trim();
    input.value = '';
    this.busca.set('');
    if (!codigo) return;
    this.dispensarAvisos();
    const existente = this.linhas().find((l) => l.produto.codigo_barras === codigo);
    if (existente) {
      this.adicionar(existente.produto);
      return;
    }
    this.api.porCodigo(codigo).subscribe({
      next: ({ quantidade, ...p }) => this.adicionar(p, quantidade),
      error: (e) => this.codigoRecusado(codigo, e),
    });
  }

  private codigoRecusado(codigo: string, e: { status?: number; error?: { detail?: { codigo_balanca?: number } } }): void {
    const semProduto = e.error?.detail?.codigo_balanca != null;
    if (semProduto || e.status === 422) this.avisoEtiqueta.set({ texto: mensagemDeErro(e), semProduto });
    else if (e.status === 404) this.naoEncontrado.set(codigo);
    else this.erro.set(mensagemDeErro(e, 'Não foi possível ler o código. Passe de novo.'));
  }

  /** Some com os avisos da leitura anterior. */
  dispensarAvisos(): void {
    this.naoEncontrado.set(null);
    this.avisoEtiqueta.set(null);
    this.erro.set(null);
  }

  adicionar(p: ProdutoLinha, quantidade = 1): void {
    this.registrada.set(null);
    this.linhas.update((ls) => {
      const i = ls.findIndex((l) => l.produto.id === p.id);
      if (i < 0) return [{ produto: p, quantidade }, ...ls];
      const copia = [...ls];
      copia[i] = { ...copia[i], quantidade: arredondar(copia[i].quantidade + quantidade) };
      return copia;
    });
    this.destaque.set(p.id);
    afterNextRender(() => this.mostrarItem(p.id), { injector: this.injector });
    setTimeout(() => {
      if (this.destaque() === p.id) this.destaque.set(null);
    }, 1500);
  }

  /** Rola só a lista do cupom até o item; scrollIntoView mexeria também na página. */
  private mostrarItem(id: number): void {
    const lista = this.itens()?.nativeElement;
    const item = document.getElementById(`cupom-${id}`);
    if (!lista || !item) return;
    if (item.offsetTop < lista.scrollTop) lista.scrollTop = item.offsetTop;
    else if (item.offsetTop + item.offsetHeight > lista.scrollTop + lista.clientHeight) lista.scrollTop = item.offsetTop + item.offsetHeight - lista.clientHeight;
  }

  /** Soma 1 do produto achado, limpa a pesquisa e deixa o campo pronto para o próximo. */
  escolherDaBusca(p: ProdutoLinha): void {
    this.dispensarAvisos();
    this.adicionar(p);
    this.busca.set('');
    this.focar();
  }

  naVenda(id: number): number {
    return this.linhas().find((l) => l.produto.id === id)?.quantidade ?? 0;
  }

  mudarQtd(id: number, qtd: number): void {
    if (!(qtd > 0)) {
      this.remover(id);
      return;
    }
    this.linhas.update((ls) => ls.map((l) => (l.produto.id === id ? { ...l, quantidade: arredondar(qtd) } : l)));
  }

  remover(id: number): void {
    this.linhas.update((ls) => ls.filter((l) => l.produto.id !== id));
    this.focar();
  }

  limpar(): void {
    this.linhas.set([]);
    this.dispensarAvisos();
    this.busca.set('');
    this.focar();
  }

  copiarPix(texto: string): void {
    navigator.clipboard.writeText(texto).then(() => {
      this.copiado.set(true);
      setTimeout(() => this.copiado.set(false), 2000);
    });
  }

  private limparPagamento(): void {
    this.forma.set(null);
    this.parcelas.set(1);
    this.observacao.set('');
    this.erro.set(null);
  }

  fecharSoValor(): void {
    this.soValor.set(false);
    this.limparPagamento();
    this.focar();
  }

  abrirSoValor(): void {
    this.limparPagamento();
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
          this.limparPagamento();
          this.registrada.set(v);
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
          this.linhas.set([]);
          this.limparPagamento();
          this.registrada.set(v);
          setTimeout(() => this.focar()); // o campo só aceita foco depois que a tela destrava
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
        this.fecharEstorno();
        if (this.registrada()?.id === v.id) this.registrada.set(null);
        this.hoje.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }
}
