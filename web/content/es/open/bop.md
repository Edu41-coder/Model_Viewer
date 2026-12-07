# Balanza de pagos (hoja ampliada, External Sector Dashboard)

**Qué muestra.** La balanza de pagos en dólares de cada escenario, construida a partir del equilibrio del modelo con tipo de cambio flexible. Reproduce el modo A de la hoja *External Sector Dashboard* del libro ampliado (MAY2017). Sin restricción de financiamiento externo, la cuenta financiera se ajusta a la cuenta corriente (D-30).

## Ecuaciones

**Precios y tipo de cambio nominal:**
- inflación externa: $\pi^{EXT}_t=(1+\bar\pi^{EXT})(1+\ln P^X_t)^{\nu}(1+\ln P^{IM}_t)^{1-\nu}-1$;
- tipo de cambio nominal: $S_t=S_{t-1}\dfrac{1+\pi_t}{1+\pi^{EXT}_t}(1+q_t)$.

**Comercio en USD:**
- exportaciones: $X^{USD}=X_t(1+g^X_t)/S_t$, con $1+g^X=(1+\ln P^X)\,S_t/S^{ref}$;
- importaciones: igual, con el precio de importación;
- balanza comercial: $TB=X^{USD}-IM^{USD}$.

**Cuenta corriente:** $CA=TB-i^{USD}\left[D^*_{t-1}+\tfrac12(D^*_t-D^*_{t-1})\right]+TR$, con la tasa en USD $i^{USD}=(1+\bar r^{EXT})(1+\bar{rp})(1+\pi^{EXT})(1+efp)-1$ menos el ajuste por la inflación externa debida a los TT.

**Cuenta financiera:** $FA=-CA+\Delta R$. Se reparte en:
- IED y cartera (exógenas);
- la mitad del financiamiento externo del gobierno en bonos y la otra mitad en préstamos;
- un residuo de corto plazo.

## Intuición

- Una caída de los **términos de intercambio** reduce el valor en dólares de las exportaciones y empeora la cuenta corriente, aunque la depreciación real compense una parte.
- Una **intervención cambiaria** ($\Delta R<0$: venta de reservas) financia una parte del déficit sin endeudamiento externo nuevo.
- Un **flujo de la cuenta financiera** $ka$ (entrada de capitales) aprecia la moneda hasta que $NX$ cae exactamente en $ka$. Las reservas no cambian, porque el tipo de cambio es flexible (D-30).

## Qué desplaza las barras

- **Shocks de precios externos:** $\ln TT$ y los precios de exportación e importación.
- **Shocks financieros:** el $efp$ (vía la tasa en USD y $q$), $ka$ y la intervención $\Delta R$.
- **Supuestos de las cuentas satélite:** transferencias, IED, cartera y deuda inicial, en la barra lateral.

Las identidades se verifican en `tests/test_accounts.py`: $CA+FA_{sin\ reservas}-\Delta R=0$.
