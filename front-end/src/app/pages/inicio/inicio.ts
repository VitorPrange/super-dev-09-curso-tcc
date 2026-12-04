import { DatePipe } from '@angular/common';
import { Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { InicioService } from '../../core/acompanhamento';
import { reais } from '../../core/api';
import { NOME_ESTADO, numeroNota } from '../../core/notas';
import { Icon } from '../../shared/icon';
import { Total } from '../../shared/total';
import { PrimeiroAcesso } from './primeiro-acesso';

/** Início (4.1) com os dados da API; sem produtos nem notas vira o Primeiro acesso (X2). */
@Component({
  selector: 'app-inicio',
  imports: [RouterLink, Icon, DatePipe, PrimeiroAcesso, Total],
  templateUrl: './inicio.html',
})
export class Inicio {
  private readonly api = inject(InicioService);
  protected readonly reais = reais;
  protected readonly numeroNota = numeroNota;
  protected readonly nomeEstado = NOME_ESTADO;

  readonly dados = rxResource({ stream: () => this.api.inicio() });
  readonly fator = computed(() => (1 + (this.dados.value()?.margem.percentual ?? 0) / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 }));

  /** Link do botão principal conforme o estado da nota em destaque. */
  linkNota(id: number, estado: string): (string | number)[] {
    if (estado === 'AGUARDANDO_CIENCIA') return ['/notas', id];
    return ['/notas', id, 'itens'];
  }
}
