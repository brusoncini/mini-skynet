class Conta:
    def __init__(self,saldo=0): self.saldo=saldo
    def depositar(self,valor): self.saldo+=valor
    def transferir(self,valor,destino):
        if valor<=0 or valor>self.saldo: raise ValueError('Valor inválido')
        self.saldo-=valor
        destino.depositar(valor)
