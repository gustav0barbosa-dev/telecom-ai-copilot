# Configuração do roteador

## Acessar a página do roteador

1. Conecte o computador ou celular na rede do roteador.
2. Veja na etiqueta do equipamento o endereço, o usuário e a senha de administração. Endereços comuns são 192.168.0.1, 192.168.1.1 e 192.168.15.1.
3. Digite o endereço na barra do navegador, e não na busca.
4. Se não abrir, confira nas configurações de rede do aparelho o endereço do gateway padrão.

## Trocar nome e senha do Wi-Fi

1. Acesse a página do roteador.
2. Abra a seção Wi-Fi, Wireless ou Rede sem fio.
3. Altere o nome da rede (SSID), se quiser.
4. Em segurança, escolha WPA2 ou WPA3. Não use WEP nem rede aberta.
5. Crie uma senha com pelo menos 12 caracteres e salve.
6. Reconecte todos os aparelhos com a senha nova.

O atendente não deve pedir nem anotar a senha do cliente.

## Restaurar o padrão de fábrica

Apaga todas as configurações, inclusive nome e senha do Wi-Fi e, em alguns modelos, os dados de conexão. Use como último recurso.

1. Confirme que o cliente tem a etiqueta com os dados de fábrica.
2. Se o roteador for do próprio cliente, confirme que ele tem os dados de conexão.
3. Com o equipamento ligado, pressione o botão RESET por 10 segundos com um clipe.
4. Aguarde 5 minutos e conecte com o nome e a senha da etiqueta.

## Criar rede de visitantes

1. Acesse a página do roteador e abra Rede de visitantes ou Guest.
2. Ative a rede e defina nome e senha diferentes da principal.
3. Mantenha desativado o acesso à rede local, para que visitantes não vejam os aparelhos da casa.

## Abrir portas no roteador

1. Defina um IP fixo para o aparelho que receberá a conexão.
2. Na página do roteador, abra Redirecionamento de portas, NAT ou Port Forwarding.
3. Informe a porta, o protocolo (TCP ou UDP) e o IP do aparelho.
4. Teste de fora da rede.

Se não funcionar, o cliente pode estar em CGNAT, em que vários clientes dividem o mesmo IP público. Nesse caso o redirecionamento não funciona por IPv4; verifique a opção de IP fixo ou o uso de IPv6. Abra somente as portas necessárias.

## Usar roteador próprio em modo bridge

Em modo bridge, a ONT só entrega a conexão e o roteador do cliente controla a rede.

1. Confirme se a ONT permite modo bridge.
2. Anote o tipo de autenticação da conexão antes de alterar.
3. Desative o Wi-Fi da ONT para não haver duas redes.
4. Ligue a porta LAN da ONT na porta WAN do roteador.
5. Configure a conexão no roteador do cliente.
