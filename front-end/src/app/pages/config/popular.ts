import { HttpClient, httpResource } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { API_URL, mensagemDeErro } from '../../core/api';
import { Icon } from '../../shared/icon';

interface Resultado {
  criados: number;
  ja_existiam: number;
  ignorados: number;
}

const URL = `${API_URL}/sistema/demonstracao`;

/** Cadastra os produtos da planilha de mercadorias. Na primeira vez pede o arquivo; depois, é só clicar. */
@Component({
  selector: 'app-popular',
  imports: [Icon, RouterLink],
  template: `
<div class="card p24">
  <h2>Popular para demonstração</h2>
  <p>Cadastra todos os produtos da planilha de mercadorias, com categoria, preço, custo e estoque. O que já existe não muda, então dá para clicar de novo sem duplicar.</p>
  @if (erro(); as e) { <div class="alert err" role="alert"><app-icon name="alert" /><span>{{ e }}</span></div> }
  @if (resultado(); as r) {
    <div class="alert ok" role="status"><app-icon name="check-circle" /><span>
      {{ r.criados }} produtos cadastrados. {{ r.ja_existiam }} já existiam. {{ r.ignorados }} linhas ignoradas.
      <a routerLink="/produtos">Ver produtos</a></span></div>
  }
  @if (ocupado()) { <p class="small mut" role="status">Cadastrando os produtos. Pode levar alguns segundos…</p> }
  @if (planilha.hasValue()) {
    @if (confirmando()) {
      <div class="alert warn" role="alert"><app-icon name="alert" /><span>Os produtos entram no banco deste computador, junto com os dados que já estão nele. Não há botão para desfazer.</span></div>
      <div class="row g8">
        <button type="button" class="btn primary" (click)="popular()">Popular agora</button>
        <button type="button" class="btn" (click)="confirmando.set(false)">Cancelar</button>
      </div>
    } @else {
      <div class="row g8">
        @if (planilha.value().tem_planilha) {
          <button type="button" class="btn primary" [disabled]="ocupado()" (click)="pedir()"><app-icon name="package" />Popular</button>
        }
        <label class="btn" [class.primary]="!planilha.value().tem_planilha"><app-icon name="upload" />{{ planilha.value().tem_planilha ? 'Usar outra planilha' : 'Escolher a planilha e popular' }}
          <input #arq type="file" accept=".xlsx" class="sr-only" [disabled]="ocupado()" (change)="pedir(arq.files?.[0]); arq.value = ''" /></label>
      </div>
    }
  } @else if (planilha.error()) {
    <div class="alert err" role="alert"><app-icon name="alert" /><span>Não consegui carregar. Recarregue a página.</span></div>
  }
</div>`,
})
export class Popular {
  private readonly http = inject(HttpClient);
  private arquivo: File | undefined;

  protected readonly planilha = httpResource<{ tem_planilha: boolean }>(() => URL);
  protected readonly confirmando = signal(false);
  protected readonly ocupado = signal(false);
  protected readonly erro = signal<string | null>(null);
  protected readonly resultado = signal<Resultado | null>(null);

  protected pedir(arquivo?: File): void {
    this.arquivo = arquivo;
    this.erro.set(null);
    this.resultado.set(null);
    this.confirmando.set(true);
  }

  protected popular(): void {
    const corpo = new FormData();
    if (this.arquivo) corpo.append('arquivo', this.arquivo);
    this.confirmando.set(false);
    this.ocupado.set(true);
    this.http.post<Resultado>(URL, this.arquivo ? corpo : null).subscribe({
      next: (r) => {
        this.ocupado.set(false);
        this.resultado.set(r);
        this.planilha.reload();
      },
      error: (e) => {
        this.ocupado.set(false);
        this.erro.set(mensagemDeErro(e));
      },
    });
  }
}
