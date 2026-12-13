import { HttpClient } from '@angular/common/http';
import { Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Observable } from 'rxjs';
import { API_URL, mensagemDeErro } from '../../core/api';
import { FornecedoresService } from '../../core/financeiro';
import { mascarar } from '../../core/mascaras';
import { Categoria } from '../../core/produtos';
import { Icon } from '../../shared/icon';
import { CampoMascara } from '../../shared/mascara';
import { Escolha, Opcao } from '../../shared/escolha';
import { ConfigNav } from './config-nav';

type TipoRegra = 'NCM' | 'CATEGORIA' | 'LISTA' | 'PALAVRA' | 'FORNECEDOR';
interface ValorRegra { id: number; valor: string; rotulo: string }
interface Regra { tipo: TipoRegra; ativa: boolean; valores: ValorRegra[] }
interface Opcoes {
  mostrar_restritos: boolean;
  regra_ncm_ativa: boolean;
  regra_categoria_ativa: boolean;
  regra_lista_ativa: boolean;
  regra_palavra_ativa: boolean;
  regra_fornecedor_ativa: boolean;
}
interface Restritas { opcoes: Opcoes; regras: Regra[]; produtos_restritos: number }
interface Previa { passam_a_restritos: number; deixam_de_ser: number }

const CAMPO: Record<TipoRegra, keyof Opcoes> = {
  NCM: 'regra_ncm_ativa',
  CATEGORIA: 'regra_categoria_ativa',
  LISTA: 'regra_lista_ativa',
  PALAVRA: 'regra_palavra_ativa',
  FORNECEDOR: 'regra_fornecedor_ativa',
};
const INFO: Record<TipoRegra, { nome: string; precisao: string; classe: string; aviso: string }> = {
  NCM: { nome: 'NCM', precisao: 'Precisão alta', classe: '', aviso: 'Digite o NCM completo, com os 8 números (ex.: 3808.93.24). Só o produto com exatamente esse NCM é marcado.' },
  CATEGORIA: { nome: 'Categoria', precisao: 'Precisão alta', classe: '', aviso: 'Clique numa categoria para marcar ou desmarcar.' },
  LISTA: { nome: 'Lista importada (CSV)', precisao: 'Precisão alta', classe: '', aviso: 'Códigos de barras ou códigos de produto na primeira coluna. Importar um arquivo novo substitui a lista e liga a regra.' },
  PALAVRA: { nome: 'Palavras na descrição', precisao: 'Precisão média', classe: 'amb', aviso: 'Falsos positivos podem esconder um item que não é restrito.' },
  FORNECEDOR: { nome: 'Fornecedor', precisao: 'Precisão baixa', classe: 'red', aviso: 'Marca todos os itens dos fornecedores escolhidos, mesmo os que não são restritos.' },
};

/** C8 — Vendas restritas: regras automáticas (liga/desliga) + marca manual que sempre vence. */
@Component({
  selector: 'app-cfg-restritas',
  imports: [Icon, ConfigNav, Escolha, Opcao, CampoMascara],
  styles: `button.toggle { border: 0; cursor: pointer; } button.chip { font: inherit; cursor: pointer; }`,
  templateUrl: './restritas.html',
})
export class CfgRestritas {
  private readonly http = inject(HttpClient);
  private readonly fornecedoresApi = inject(FornecedoresService);
  private readonly url = `${API_URL}/restritas`;
  protected readonly info = INFO;
  protected readonly campo = CAMPO;
  protected readonly mascarar = mascarar;

  readonly dados = rxResource({ stream: () => this.http.get<Restritas>(this.url) });
  readonly previa = rxResource({ stream: () => this.http.get<Previa>(`${this.url}/previa`) });
  readonly categorias = rxResource({ stream: () => this.http.get<Categoria[]>(`${API_URL}/categorias`) });
  readonly fornecedores = rxResource({ stream: () => this.fornecedoresApi.listar('') });

  /** Opções editadas na tela; voltam ao que está salvo sempre que os dados recarregam. */
  readonly opcoes = linkedSignal(() => this.dados.value()?.opcoes ?? null);
  readonly alterado = computed(() => {
    const salvo = this.dados.value()?.opcoes;
    const atual = this.opcoes();
    return !!salvo && !!atual && (Object.keys(salvo) as (keyof Opcoes)[]).some((k) => salvo[k] !== atual[k]);
  });
  readonly categoriasMarcadas = computed(
    () => new Set(this.dados.value()?.regras.find((r) => r.tipo === 'CATEGORIA')?.valores.map((v) => v.valor) ?? []),
  );
  readonly mudancas = computed(() => {
    const p = this.previa.value();
    return p ? p.passam_a_restritos + p.deixam_de_ser : 0;
  });

  readonly salvando = signal(false);
  readonly dispensado = signal(false);
  readonly mensagem = signal<string | null>(null);
  readonly erro = signal<string | null>(null);

  alternar(campo: keyof Opcoes): void {
    const o = this.opcoes();
    if (o) this.opcoes.set({ ...o, [campo]: !o[campo] });
  }

  descartar(): void {
    this.opcoes.set(this.dados.value()?.opcoes ?? null);
  }

  salvar(): void {
    const o = this.opcoes();
    if (!o) return;
    this.salvando.set(true);
    this.executar(this.http.put<Restritas>(`${this.url}/opcoes`, o), 'Regras salvas.', () => this.salvando.set(false));
  }

  /** Fornecedor escolhido na regra "Fornecedor", antes de clicar em Adicionar. */
  readonly fornEscolhido = signal<string | number>('');

  adicionarFornecedor(): void {
    const valor = String(this.fornEscolhido());
    if (!valor) return;
    this.executar(this.http.post<Restritas>(`${this.url}/valores`, { tipo: 'FORNECEDOR', valor }), null, () => this.fornEscolhido.set(''));
  }

  adicionar(tipo: TipoRegra, campo: HTMLInputElement): void {
    const valor = campo.value.trim();
    if (!valor) return;
    this.executar(this.http.post<Restritas>(`${this.url}/valores`, { tipo, valor }), null, () => (campo.value = ''));
  }

  remover(v: ValorRegra): void {
    this.executar(this.http.delete<Restritas>(`${this.url}/valores/${v.id}`), null);
  }

  marcarCategoria(c: Categoria): void {
    const existente = this.dados.value()?.regras.find((r) => r.tipo === 'CATEGORIA')?.valores.find((v) => v.valor === String(c.id));
    if (existente) this.remover(existente);
    else this.executar(this.http.post<Restritas>(`${this.url}/valores`, { tipo: 'CATEGORIA', valor: String(c.id) }), null);
  }

  importarLista(campo: HTMLInputElement): void {
    const arquivo = campo.files?.[0];
    if (!arquivo) return;
    const form = new FormData();
    form.append('arquivo', arquivo);
    this.executar(this.http.post<Restritas>(`${this.url}/lista`, form), `Lista importada: ${arquivo.name}.`, () => (campo.value = ''));
  }

  reaplicar(): void {
    this.erro.set(null);
    this.http.post<Previa>(`${this.url}/reaplicar`, {}).subscribe({
      next: (r) => {
        this.mensagem.set(`Regras reaplicadas: ${r.passam_a_restritos} produto(s) marcado(s), ${r.deixam_de_ser} desmarcado(s).`);
        this.dados.reload();
        this.previa.reload();
      },
      error: (e) => this.erro.set(mensagemDeErro(e)),
    });
  }

  private executar(pedido: Observable<Restritas>, ok: string | null, depois?: () => void): void {
    this.erro.set(null);
    this.mensagem.set(null);
    pedido.subscribe({
      next: (r) => {
        depois?.();
        this.dados.set(r);
        this.dispensado.set(false);
        this.previa.reload();
        if (ok) this.mensagem.set(ok);
      },
      error: (e) => {
        depois?.();
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
