(function () {
    "use strict";
    angular.module('map.ctrl', ['Core.Api', 'Core.CONSTANTS', 'Core.Sica', 'ngMap', 'ui-rangeSlider'])

        .controller('MapCtrl', ['CONSTANTS', 'sica', '$rootScope', '$scope', '$http', '$timeout', 'CertificadoMunicipioService', 'CertificadoConselhoService', 'CertificadoInstanciaService', 'RelatorioAtividadesTuristicasService', '$window', '$location',
            function (CONSTANTS, sica, $rootScope, $scope, $http, $timeout, CertificadoMunicipioService, CertificadoConselhoService, CertificadoInstanciaService, RelatorioAtividadesTuristicasService, $window, $location) {

            var alturaTela = $(window).height();
            $("#map").css("height", alturaTela - 33);

            $(window).resize(function () {
                alturaTela = $(window).height();
                $("#map").css("height", alturaTela - 33);
            });
            $scope.enviroment_url_rel = '';
            if($location.absUrl().match("hlog.turismo")){
                $scope.enviroment_url_rel = 'https://sistema.mapa.hlog.turismo.gov.br/geolocalizacao';
            }else if($location.absUrl().match("mapa.turismo")){
                $scope.enviroment_url_rel = 'https://sistema.mapa.turismo.gov.br/geolocalizacao';
            }else if($location.absUrl().match("localhost")){
                $scope.enviroment_url_rel = 'http://localhost:8082';
            }else{
                $scope.enviroment_url_rel = 'https://sistema.mapa.turismo.gov.br/geolocalizacao';
            }
            $scope.enviroment_url_qlik_dashboard = "https://paineis.turismo.gov.br/sense/app/36c00751-a314-41f9-8e26-515da232975b/sheet/ukJn/state/analysis";
            $scope.loading = true;
            $scope.loadingBox = false;
            $scope.loadingSearch = false;

            $scope.categorias = [
                {
                    value: "1",
                    name: "Município turístico"
                },
                {
                    value: "2",
                    name: "Município com oferta turística complementar"
                },
                {
                    value: "3",
                    name: "Município de apoio ao turismo"
                }
            ];

            var map;
            var dynPolygonRegion = [];
            var dynPolygons = [];
            $scope.validFilters = true;
            $rootScope.mapButton = true;
            $scope.dynMarkers = [];

            $scope.inforWindowList = [];
            $scope.inforWindowMouseOverList = [];

            $scope.user = {};

            $scope.resumo = {
                ano: null,
                totalRegioes: 0,
                totalMunicipios: 0
            };

            $scope.formData = {
                listaUfs: {},
                totalRegistros: 0,
                aeroportos: [],
                obrasInfraestrutura: {
                    listaLocalidades: {},
                    uf: {},
                    municipio: {},
                    filtros: {},
                    filtrosSelecionados: {
                        nuUf: null,
                        nuLocalidade: null,
                        noSituacaoContrato: null,
                        noSituacaoObra: null,
                        noPartido: null,
                        noParlamentar: null,
                        noTipo: null,
                        nuAno: null,
                        nuMinDesbloqueado: null,
                        nuMaxDesbloqueado: null,
                        nuMinLiberado: null,
                        nuMaxLiberado: null,
                        nuMinPercentualRealizado: null,
                        nuMaxPercentualRealizado: null,
                        nuMinRepasse: null,
                        nuMaxRepasse: null
                    },
                    resultado: {}
                },
                indiceCompetitividade: {
                    listaUfs: {},
                    listaLocalidades: {},
                    uf: {},
                    inCapital: false,
                    municipio: {},
                    filtros: {},
                    filtrosSelecionados: {
                        nuUf: null,
                        nuLocalidade: null,
                        inCapital: null,
                        nuMinIndice: null,
                        nuMaxIndice: null,
                    },
                    indice: '',
                    resultado: {}
                },
                meiosHospedagem: {
                    listaLocalidades: {},
                    uf: {},
                    municipio: {},
                    estabelecimento: '',
                    snrhos: {
                        webservice: '',
                        online: '',
                        offline: ''
                    },
                    sbclass: {
                        rate: ''
                    },
                    cadastur: {
                        regulares: '',
                        naoRegulares: ''
                    },
                    resultado: {}
                },
                turismoAcessivel: {
                    listaCategorias: {},
                    listaLocalidades: {},
                    uf: {},
                    municipio: {},
                    categoria: {},
                    inAuditivo: false,
                    inFisica: false,
                    inMobilidade: false,
                    inVisual: false,
                    resultado: {}
                },
                mapaDoTurismo: {
                    listaLocalidades: {},
                    listaRegioes: {},
                    listaUfs: {},
                    listaRegioesTuristica: {},
                    listaRegioesTuristicaOriginal: {},
                    listaClusters: $scope.categorias,
                    regiao: {},
                    regiaoTuristica: null,
                    uf: {},
                    municipio: {},
                    cluster: [],
                    resultado: {},
                    quadroResumo: {
                        visible: false,
                        macro: 0,
                        uf: 0,
                        regioes: 0,
                        municipios: 0
                    }
                },
                regionalizacao: {
                    listaLocalidades: {},
                    listaRegioes: {},
                    listaUfs: {},
                    listaRegioesTuristica: {},
                    listaRegioesTuristicaOriginal: {},
                    listaClusters: $scope.categorias,
                    regiao: {},
                    regiaoTuristica: null,
                    uf: {},
                    municipio: {},
                    cluster: [],
                    resultado: {},
                    clusterResult: {
                        visible: false,
                        a: 0,
                        b: 0,
                        c: 0,
                        ap: 0,
                        bp: 0,
                        cp: 0,
                    }
                },
                relatorioAtividadesTuristicas:{
                    municipio: {}
                },
                listaRelatorios: {
                    relatorios: ["Atividades Turísticas PDF","Atividades Turísticas Excel","Município Categorizado Detalhado PDF", "Município Categorizado Detalhado Excel"],
                    relatorio: {}
                },
                filtroRelatorio: {
                    listaRegioes: {},
                    listaUfs: {},
                    listaAnosAtualizacao: {},
                    listaClusters: $scope.categorias
                },
                filtroRelatorioQuantitatioMunicipal: {
                    regiao: {},
                    uf: {},
                    anoAtualizacao: []
                },
                filtroRelatorioAtividadeTuristica:{
                    listaLocalidades: {},
                    regiao: {},
                    uf: {},
                    municipio: {},
                },
                filtroRelatorioAtividadeTuristicaXls:{
                    listaLocalidades: {},
                    regiao: {},
                    uf: {},
                    municipio: {},
                },
                filtroRelatorioInseridos: {
                    regiao: {},
                    uf: {},
                    anoInicial: {},
                    anoFinal: {},
                    cluster: []
                }
            };

            $scope.init = function () {
                $http({method: 'GET', url: './rest/publico/dne/listaRegiao'})
                    .success(function (data, status, headers, config) {
                        $scope.formData.mapaDoTurismo.listaRegioes = data;
                        $scope.formData.regionalizacao.listaRegioes = data;
                        $scope.formData.filtroRelatorio.listaRegioes = data;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });

                $http({method: 'GET', url: './rest/publico/regionalizacao/listar/regioes-turisticas'})
                    .success(function (data, status, headers, config) {
                        $scope.formData.mapaDoTurismo.listaRegioesTuristica = data;
                        $scope.formData.mapaDoTurismo.listaRegioesTuristicaOriginal = data;

                        $scope.formData.regionalizacao.listaRegioesTuristica = data;
                        $scope.formData.regionalizacao.listaRegioesTuristicaOriginal = data;
                        $scope.loading = false;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });
                $http({method: 'GET', url: './rest/publico/regionalizacao/listar/anos-atualizacao'})
                    .success(function (data, status, headers, config) {
                        $scope.formData.filtroRelatorio.listaAnosAtualizacao = data;
                        $scope.loading = false;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });

                $http({method: 'GET', url: './rest/publico/dne/listaUF'})
                    .success(function (data, status, headers, config) {
                        $scope.formData.listaUfs = data;
                        $scope.formData.mapaDoTurismo.listaUfs = data;
                        $scope.formData.regionalizacao.listaUfs = data;
                        $scope.formData.filtroRelatorio.listaUfs = data;
                        $scope.loading = false;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });

                $http({method: 'GET', url: './rest/publico/regionalizacao/listar/ufs'})
                    .success(function (data, status, headers, config) {
                        $scope.formData.indiceCompetitividade.listaUfs = data;
                        $scope.loading = false;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });

                // $http({method: 'GET', url: './rest/publico/turismoAcessivel/categorias'})
                //     .success(function (data, status, headers, config) {
                //         $scope.formData.turismoAcessivel.listaCategorias = data;
                //     })
                //     .error(function (data, status, headers, config) {
                //         $scope.alertMsg(false);
                //     });

                $http({method: 'GET', url: './rest/publico/obras/filtros'})
                    .success(function (data, status, headers, config) {
                        $scope.formData.obrasInfraestrutura.filtros = data;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });

                $http({method: 'GET', url: './rest/publico/regionalizacao/resumo'})
                    .success(function (data, status, headers, config) {
                        $scope.resumo = data;
                    })
                    .error(function (data, status, headers, config) {
                        $scope.alertMsg(false);
                    });
            };

            $scope.updateFiltro = function () {
                $scope.limparRelatorioMapaQuantitativo();
                $scope.limparRelatorioMapaInserido();

                if ($scope.formData.listaRelatorios.relatorio == 'Quantitativo de Municípios' || $scope.formData.listaRelatorios.relatorio == 'Quantitativo de Regiões' || $scope.formData.listaRelatorios.relatorio == 'Municípios por Categoria') {
                    var str = $('.filtroBox').attr('class');
                    if (!(str.indexOf("menor") >= 0)) {
                        $(".filtroBox").removeClass("maior");
                        $(".filtroBox").toggleClass("menor")
                    }
                } else if ($scope.formData.listaRelatorios.relatorio == 'Municípios Inseridos e Não Contemplados no Mapa'
                    || $scope.formData.listaRelatorios.relatorio == 'Município Categorizado Detalhado Excel'
                    || $scope.formData.listaRelatorios.relatorio == 'Atividades Turísticas Excel'
                    || $scope.formData.listaRelatorios.relatorio == 'Município Categorizado Detalhado PDF'
                    || $scope.formData.listaRelatorios.relatorio == 'Atividades Turísticas PDF') {
                        $(".filtroBox").removeClass("menor"); // tira menor se tiver
                        if (!$(".filtroBox").hasClass("maior")) {
                            $(".filtroBox").addClass("maior"); // só adiciona se não tiver
                        }
                } else {
                    $(".filtroBox").removeClass("menor");
                    $(".filtroBox").removeClass("maior")
                }
            };

            /***************/
            /**** FILTRO ****/
            /***************/
            $scope.openOverlay1 = function () {
                $(".overlay").fadeToggle();
                $(".filtroBox").removeClass("animated zoomOut");
                $(".filtroBox").toggleClass("animated zoomIn");
                $(".filtroBox").css("display", "block");
            };

            $scope.openDashboard = function (){
                $window.open($scope.enviroment_url_qlik_dashboard, '_blank');
            }

            $scope.closeOverlay1 = function () {
                $(".filtroBox").fadeToggle();
                $(".filtroBox").css("display", "none");
                $(".overlay").fadeToggle();
                $scope.limparRelatorioMapaQuantitativo();
                $scope.limparRelatorioMapaInserido();
                $scope.formData.listaRelatorios.relatorio = {};
                $scope.updateFiltro();
            };


            $scope.alertMsg = function (bool) {
                if (bool == false) {
                    $scope.validFilters = true;
                    sweetAlert("Oops...", 'Ocorreu um erro ao carregar os filtros, por favor tente acessar novamente. Se o problema persistir, contacte o administrador do sistema.', "error");
                }
            };

            $scope.pesquisarLocalidadeDaUf = function (method) {
                var idUf = null;
                var url = './rest/publico/dne/localidadesDaUF';

                if (method === 'meiosHospedagem') {
                    idUf = $scope.formData.meiosHospedagem.uf.nuUf;
                }
                if (method === 'obrasInfraestrutura') {
                    idUf = $scope.formData.obrasInfraestrutura.uf.nuUf;
                }
                if (method === 'indiceCompetitividade') {
                    idUf = $scope.formData.indiceCompetitividade.uf.nuUf;
                }
                if (method === 'turismoAcessivel') {
                    idUf = $scope.formData.turismoAcessivel.uf.nuUf;
                }

                if (method === 'regionalizacao') {
                    if ($scope.formData.regionalizacao.uf == null) {
                        $scope.formData.regionalizacao.listaRegioesTuristica = $scope.formData.regionalizacao.listaRegioesTuristicaOriginal;
                        $scope.formData.regionalizacao.listaLocalidades = [];
                        $scope.formData.regionalizacao.municipio = {};
                        $scope.listarRegioesTuristicasPorRegiao('regionalizacao');
                        $scope.loading = false;
                        return;
                    }
                    idUf = $scope.formData.regionalizacao.uf.nuUf;
                    url = './rest/publico/dne/localidadesDaUfSemShape';
                }

                if(method === 'relatorioAtividadesTuristicas'){
                    if ($scope.formData.filtroRelatorioAtividadeTuristica.uf == null) {
                        $scope.formData.filtroRelatorioAtividadeTuristica.listaLocalidades = [];
                        $scope.formData.filtroRelatorioAtividadeTuristica.municipio = {};
                        $scope.loading = false;
                        return;
                    }
                    idUf = $scope.formData.filtroRelatorioAtividadeTuristica.uf.nuUf;
                    url = './rest/publico/dne/localidadesDaUfSemShape';
                }

                if (method === 'mapaDoTurismo') {
                    if ($scope.formData.mapaDoTurismo.uf == null) {
                        $scope.listarRegioesTuristicasPorRegiao('mapaDoTurismo');
                        $scope.formData.regionalizacao.listaRegioesTuristica = $scope.formData.mapaDoTurismo.listaRegioesTuristicaOriginal;
                        $scope.formData.mapaDoTurismo.listaLocalidades = [];
                        $scope.formData.mapaDoTurismo.municipio = {};
                        $scope.loading = false;
                        return;
                    }

                    idUf = $scope.formData.mapaDoTurismo.uf.nuUf;
                    url = './rest/publico/dne/localidadesDaUfSemShape';
                }

                if ((idUf != null) && (method != 'indiceCompetitividade')) {
                    $scope.loading = true;
                    $http({method: 'GET', url: url, params: {nuUf: idUf}})
                        .success(function (data, status, headers, config) {
                            if (method === 'meiosHospedagem') {
                                $scope.formData.meiosHospedagem.listaLocalidades = data;
                            }
                            if (method === 'obrasInfraestrutura') {
                                $scope.formData.obrasInfraestrutura.listaLocalidades = data;
                            }
                            if (method === 'indiceCompetitividade') {
                                $scope.formData.indiceCompetitividade.listaLocalidades = data;
                            }
                            if (method === 'turismoAcessivel') {
                                $scope.formData.turismoAcessivel.listaLocalidades = data;
                            }
                            if (method === 'regionalizacao') {
                                $scope.formData.regionalizacao.listaLocalidades = data;
                            }
                            if (method === 'mapaDoTurismo') {
                                $scope.formData.mapaDoTurismo.listaLocalidades = data;
                            }
                            if(method === 'relatorioAtividadesTuristicas'){
                                $scope.formData.filtroRelatorioAtividadeTuristica.listaLocalidades = data;
                            }

                            $scope.loading = false;
                        })
                        .error(function (data, status, headers, config) {
                            $scope.loading = false;
                            alert('Erro ao buscar as Localidades por UF');
                        });
                }

                if ((idUf != null) && (method === 'indiceCompetitividade')) {
                    $scope.loading = true;
                    $http({
                        method: 'GET',
                        url: './rest/publico/regionalizacao/listar/localidades',
                        params: {nuUf: idUf, inCapital: $scope.formData.indiceCompetitividade.inCapital}
                    })
                        .success(function (data, status, headers, config) {
                            $scope.formData.indiceCompetitividade.listaLocalidades = data;
                            $scope.loading = false;
                        })
                        .error(function (data, status, headers, config) {
                            $scope.loading = false;
                            alert('Erro ao buscar as Localidades por UF');
                        });
                }
            };

            $scope.listarUfPorRegiaoRelatorio = function (tipoAba) {
                var nuRegiao = null;
                if (tipoAba === 'filtroRelatorio') {
                    if ($scope.formData.filtroRelatorioQuantitatioMunicipal.regiao == null) {
                        $scope.formData.filtroRelatorio.listaUfs = $scope.formData.listaUfs;
                        $scope.formData.filtroRelatorioQuantitatioMunicipal.uf = null
                        return;
                    }
                    nuRegiao = $scope.formData.filtroRelatorioQuantitatioMunicipal.regiao.nuRegiao;
                    $scope.formData.filtroRelatorioQuantitatioMunicipal.uf = {};
                }

                if (tipoAba === 'filtroRelatorio1') {
                    if ($scope.formData.filtroRelatorioInseridos.regiao == null) {
                        $scope.formData.filtroRelatorioInseridos.regiao = null;
                        $scope.formData.filtroRelatorioInseridos.uf = null
                        $scope.formData.filtroRelatorio.listaUfs = $scope.formData.listaUfs;
                        return;
                    }
                    nuRegiao = $scope.formData.filtroRelatorioInseridos.regiao.nuRegiao;
                    $scope.formData.filtroRelatorioInseridos.uf = {};
                }

                $http({
                    method: 'GET',
                    url: './rest/publico/regionalizacao/listar/uf/regiao',
                    params: {nuRegiao: nuRegiao}
                })
                .success(function (data, status, headers, config) {
                    if (tipoAba === 'filtroRelatorio') {
                        $scope.formData.filtroRelatorio.listaUfs = data;
                    }
                    if (tipoAba === 'filtroRelatorio1') {
                        $scope.formData.filtroRelatorio.listaUfs = data;
                    }
                })
                .error(function (data, status, headers, config) {
                    alert('Erro ao buscar as Localidades por UF');
                });
            };

            $scope.listarUfPorRegiao = function (tipoAba) {
                $scope.loading = true;
                var nuRegiao = null;

                if (tipoAba === 'regionalizacao') {
                    if ($scope.formData.regionalizacao.regiao == null) {
                        $scope.formData.regionalizacao.listaUfs = $scope.formData.listaUfs;
                        $scope.loading = false;
                        return;
                    }
                    nuRegiao = $scope.formData.regionalizacao.regiao.nuRegiao;
                }

                if (tipoAba === 'mapaDoTurismo') {
                    if ($scope.formData.mapaDoTurismo.regiao == null) {
                        $scope.formData.mapaDoTurismo.listaUfs = $scope.formData.listaUfs;
                        $scope.loading = false;
                        return;
                    }
                    nuRegiao = $scope.formData.mapaDoTurismo.regiao.nuRegiao;
                }

                if (tipoAba === 'filtroRelatorio') {
                    if ($scope.formData.filtroRelatorioQuantitatioMunicipal.regiao == null) {
                        $scope.formData.filtroRelatorio.listaUfs = $scope.formData.listaUfs;
                        $scope.loading = false;
                        return;
                    }
                    nuRegiao = $scope.formData.filtroRelatorioQuantitatioMunicipal.regiao.nuRegiao;
                }

                if (tipoAba === 'filtroRelatorio1') {
                    if ($scope.formData.filtroRelatorioInseridos.regiao == null) {
                        $scope.formData.filtroRelatorio.listaUfs = $scope.formData.listaUfs;
                        $scope.loading = false;
                        return;
                    }
                    nuRegiao = $scope.formData.filtroRelatorioInseridos.regiao.nuRegiao;
                }

                $http({
                    method: 'GET',
                    url: './rest/publico/regionalizacao/listar/uf/regiao',
                    params: {nuRegiao: nuRegiao}
                })
                .success(function (data, status, headers, config) {
                    if (tipoAba === 'regionalizacao') {
                        $scope.formData.regionalizacao.listaUfs = data;
                    }
                    if (tipoAba === 'mapaDoTurismo') {
                        $scope.formData.mapaDoTurismo.listaUfs = data;
                    }
                    if (tipoAba === 'filtroRelatorio') {
                        $scope.formData.filtroRelatorio.listaUfs = data;
                    }
                    if (tipoAba === 'filtroRelatorio1') {
                        $scope.formData.filtroRelatorio.listaUfs = data;
                    }
                    $scope.loading = false;
                })
                .error(function (data, status, headers, config) {
                    $scope.loading = false;
                    alert('Erro ao buscar as Localidades por UF');
                });
            };

            $scope.listarRegioesTuristicasPorRegiao = function (tipoAba) {
                $scope.loading = true;
                var nuRegiao = null;

                if (tipoAba === 'regionalizacao') {
                    if ($scope.formData.regionalizacao.regiao == null) {
                        $scope.formData.regionalizacao.listaRegioesTuristica = $scope.formData.regionalizacao.listaRegioesTuristicaOriginal;
                        $scope.loading = false;
                        return;
                    }
                    nuRegiao = $scope.formData.regionalizacao.regiao.nuRegiao;
                }

                if (tipoAba === 'mapaDoTurismo') {
                    if ($scope.formData.mapaDoTurismo.regiao == null) {
                        $scope.formData.mapaDoTurismo.listaRegioesTuristica = $scope.formData.mapaDoTurismo.listaRegioesTuristicaOriginal;
                        $scope.loading = false;
                        return;
                    }
                    nuRegiao = $scope.formData.mapaDoTurismo.regiao.nuRegiao;
                }

                $http({
                    method: 'GET',
                    url: './rest/publico/regionalizacao/listar/regioes-turisticas/regiao',
                    params: {nuRegiao: nuRegiao}
                })
                .success(function (data, status, headers, config) {
                    if (tipoAba === 'regionalizacao') {
                        $scope.formData.regionalizacao.listaRegioesTuristica = data;
                    }
                    if (tipoAba === 'mapaDoTurismo') {
                        $scope.formData.mapaDoTurismo.listaRegioesTuristica = data;
                    }

                    $scope.loading = false;
                })
                .error(function (data, status, headers, config) {
                    $scope.loading = false;
                    alert('Erro ao buscar as Localidades por UF');
                });
            };

            $scope.listarRegioesTuristicasPorUf = function (tipoAba) {
                $scope.loading = true;
                var parametro = null;

                if (tipoAba === 'regionalizacao') {
                    if ($scope.formData.regionalizacao.uf == null) {
                        $scope.loading = false;
                        return;
                    }
                    parametro = $scope.formData.regionalizacao.uf.nuUf;
                }

                if (tipoAba === 'mapaDoTurismo') {
                    if ($scope.formData.mapaDoTurismo.uf == null) {
                        $scope.loading = false;
                        return;
                    }
                    parametro = $scope.formData.mapaDoTurismo.uf.nuUf;
                }

                $http({
                    method: 'GET',
                    url: './rest/publico/regionalizacao/listar/regioes-turisticas/uf',
                    params: {nuUF: parametro}
                })
                .success(function (data, status, headers, config) {
                    if (tipoAba === 'regionalizacao') {
                        $scope.formData.regionalizacao.listaRegioesTuristica = data;
                    }
                    if (tipoAba === 'mapaDoTurismo') {
                        $scope.formData.mapaDoTurismo.listaRegioesTuristica = data;
                    }
                    $scope.loading = false;
                })
                .error(function (data, status, headers, config) {
                    $scope.loading = false;
                    alert('Erro ao buscar as Localidades por UF');
                });
            };

            $scope.listarLocalidadePorRegioesTuristicas = function (tipoAba) {
                var nuRegiao = null;
                var nuUf = null;
                var noRegiaoTuristica = null;

                if (tipoAba === 'regionalizacao') {
                    if ($scope.formData.regionalizacao.regiao != null && $scope.formData.regionalizacao.regiao.nuRegiao != undefined) {
                        nuRegiao = $scope.formData.regionalizacao.regiao.nuRegiao;
                    }

                    if ($scope.formData.regionalizacao.uf != null && $scope.formData.regionalizacao.uf.nuUf != undefined) {
                        nuUf = $scope.formData.regionalizacao.uf.nuUf;
                    }
                    if ($scope.formData.regionalizacao.regiaoTuristica != null && $scope.formData.regionalizacao.regiaoTuristica.noRegiaoTuristica != undefined) {
                        noRegiaoTuristica = $scope.formData.regionalizacao.regiaoTuristica.noRegiaoTuristica;
                        nuUf = $scope.formData.regionalizacao.regiaoTuristica.nuUf;
                    }
                }

                if (tipoAba === 'mapaDoTurismo') {
                    if ($scope.formData.mapaDoTurismo.regiao != null && $scope.formData.mapaDoTurismo.regiao.nuRegiao != undefined) {
                        nuRegiao = $scope.formData.mapaDoTurismo.regiao.nuRegiao;
                    }

                    if ($scope.formData.mapaDoTurismo.uf != null && $scope.formData.mapaDoTurismo.uf.nuUf != undefined) {
                        nuUf = $scope.formData.mapaDoTurismo.uf.nuUf;
                    }
                    if ($scope.formData.mapaDoTurismo.regiaoTuristica != null && $scope.formData.mapaDoTurismo.regiaoTuristica.noRegiaoTuristica != undefined) {
                        noRegiaoTuristica = $scope.formData.mapaDoTurismo.regiaoTuristica.noRegiaoTuristica;
                        nuUf = $scope.formData.mapaDoTurismo.regiaoTuristica.nuUf;
                    }
                }

                $scope.loading = true;
                $http({
                    method: 'POST',
                    url: './rest/publico/dne/localidadesDaRegiaoTuristica',
                    data: {
                        nuRegiao: nuRegiao,
                        nuUf: nuUf,
                        noRegiaoTuristica: noRegiaoTuristica
                    }
                })
                .success(function (data, status, headers, config) {
                    if (tipoAba === 'regionalizacao') {
                        $scope.formData.regionalizacao.listaLocalidades = data;
                    }
                    if (tipoAba === 'mapaDoTurismo') {
                        $scope.formData.mapaDoTurismo.listaLocalidades = data;
                    }
                    $scope.loading = false;
                })
                .error(function (data, status, headers, config) {
                    $scope.loading = false;
                    alert('Erro ao buscar as Localidades por UF');
                });
            };

            $scope.limparFormRegionalizacaoMacroRegiao = function () {
                $scope.formData.regionalizacao.regiaoTuristica = null;
                $scope.formData.regionalizacao.uf = {};
                $scope.formData.regionalizacao.municipio = {};
            };

            $scope.limparFormMapaDoTurismoMacroRegiao = function () {
                $scope.formData.mapaDoTurismo.regiaoTuristica = null;
                $scope.formData.mapaDoTurismo.uf = {};
                $scope.formData.mapaDoTurismo.municipio = {};
            };

            $scope.limparFormRegionalizacaoUF = function () {
                $scope.formData.regionalizacao.regiaoTuristica = null;
                $scope.formData.regionalizacao.municipio = {};
            };

            $scope.limparFormMapaDoTurismoUF = function () {
                $scope.formData.mapaDoTurismo.regiaoTuristica = null;
                $scope.formData.mapaDoTurismo.municipio = {};
            };

            $scope.limparFormulario = function (method) {
                if (method === 'meiosHospedagem') {
                    $scope.formData.meiosHospedagem.listaLocalidades = {};
                    $scope.formData.meiosHospedagem.uf = {};
                    $scope.formData.meiosHospedagem.municipio = {};
                    $scope.formData.meiosHospedagem.resultado = {};

                    $scope.dynMarkers = [];
                    $scope.markerClusterer.clearMarkers();
                }
                if (method === 'obrasInfraestrutura') {
                    $scope.formData.obrasInfraestrutura.listaLocalidades = {};
                    $scope.formData.obrasInfraestrutura.uf = {};
                    $scope.formData.obrasInfraestrutura.municipio = {};
                    $scope.formData.obrasInfraestrutura.filtrosSelecionados = {
                        nuUf: null,
                        nuLocalidade: null,
                        noSituacaoContrato: null,
                        noSituacaoObra: null,
                        noPartido: null,
                        noParlamentar: null,
                        noTipo: null,
                        nuAno: null,
                        nuMinDesbloqueado: null,
                        nuMaxDesbloqueado: null,
                        nuMinLiberado: null,
                        nuMaxLiberado: null,
                        nuMinPercentualRealizado: null,
                        nuMaxPercentualRealizado: null,
                        nuMinRepasse: null,
                        nuMaxRepasse: null
                    };
                    $scope.formData.obrasInfraestrutura.resultado = {};

                    $scope.dynMarkers = [];
                    $scope.markerClusterer.clearMarkers();

                    $scope.clearPolygonRegion();

                    $scope.$broadcast('parlamentar', '');
                }
                if (method === 'indiceCompetitividade') {
                    $scope.formData.indiceCompetitividade.listaLocalidades = {};
                    $scope.formData.indiceCompetitividade.uf = {};
                    $scope.formData.indiceCompetitividade.inCapital = false,
                        $scope.formData.indiceCompetitividade.municipio = {};
                    $scope.formData.indiceCompetitividade.resultado = {};

                    angular.forEach(dynPolygons, function (value, key) {
                        value.setMap(null);
                    });
                }
                if (method === 'indiceCompetitividade-map') {
                    $scope.formData.indiceCompetitividade.resultado = {};
                    angular.forEach(dynPolygons, function (value, key) {
                        value.setMap(null);
                    });
                }
                if (method === 'turismoAcessivel') {
                    $scope.formData.turismoAcessivel.listaLocalidades = {};
                    $scope.formData.turismoAcessivel.uf = {};
                    $scope.formData.turismoAcessivel.municipio = {};
                    $scope.formData.turismoAcessivel.resultado = {};

                    $scope.dynMarkers = [];
                    $scope.markerClusterer.clearMarkers();
                }
                if (method === 'mapaDoTurismo') {
                    $scope.formData.mapaDoTurismo.listaLocalidades = {};
                    $scope.formData.mapaDoTurismo.regiao = {};
                    $scope.formData.mapaDoTurismo.regiaoTuristica = null;
                    $scope.formData.mapaDoTurismo.uf = {};
                    $scope.formData.mapaDoTurismo.municipio = {};
                    $scope.formData.mapaDoTurismo.cluster = [];
                    $scope.formData.mapaDoTurismo.resultado = {};

                    $scope.formData.mapaDoTurismo.quadroResumo.visible = false;
                    $scope.formData.mapaDoTurismo.quadroResumo.macro = 0;
                    $scope.formData.mapaDoTurismo.quadroResumo.uf = 0;
                    $scope.formData.mapaDoTurismo.quadroResumo.regioes = 0;
                    $scope.formData.mapaDoTurismo.quadroResumo.municipios = 0;

                    $('.checka').each(
                        function () {
                            if ($(this).prop("checked"))
                                $(this).prop("checked", false);
                        }
                    );

                    $scope.formData.mapaDoTurismo.listaUfs = $scope.formData.listaUfs;
                    $scope.formData.mapaDoTurismo.listaRegioesTuristica = $scope.formData.mapaDoTurismo.listaRegioesTuristicaOriginal;

                    angular.forEach(dynPolygons, function (value, key) {
                        value.setMap(null);
                    });

                    $scope.fecharTodasInfoWindows();
                    $scope.fecharTodasInfoWindowsMouseOver();
                }
                if (method === 'regionalizacao-map') {
                    $scope.formData.regionalizacao.clusterResult.visible = false;
                    $scope.formData.regionalizacao.clusterResult.a = 0;
                    $scope.formData.regionalizacao.clusterResult.b = 0;
                    $scope.formData.regionalizacao.clusterResult.c = 0;
                }
                if (method === 'regionalizacao') {
                    $scope.formData.regionalizacao.listaLocalidades = {};
                    $scope.formData.regionalizacao.regiao = {};
                    $scope.formData.regionalizacao.regiaoTuristica = null;
                    $scope.formData.regionalizacao.uf = {};
                    $scope.formData.regionalizacao.municipio = {};
                    $scope.formData.regionalizacao.cluster = [];
                    $scope.formData.regionalizacao.resultado = {};

                    $scope.formData.regionalizacao.clusterResult.visible = false;
                    $scope.formData.regionalizacao.clusterResult.a = 0;
                    $scope.formData.regionalizacao.clusterResult.b = 0;
                    $scope.formData.regionalizacao.clusterResult.c = 0;

                    $('.checka').each(
                        function () {
                            if ($(this).prop("checked"))
                                $(this).prop("checked", false);
                        }
                    );

                    $scope.formData.regionalizacao.listaUfs = $scope.formData.listaUfs;
                    $scope.formData.regionalizacao.listaRegioesTuristica = $scope.formData.regionalizacao.listaRegioesTuristicaOriginal;

                    angular.forEach(dynPolygons, function (value, key) {
                        value.setMap(null);
                    });

                    $scope.fecharTodasInfoWindows();
                    $scope.fecharTodasInfoWindowsMouseOver();
                }
                if (method === 'regionalizacao') {
                    $scope.formData.regionalizacao.clusterResult.visible = false;
                    $scope.formData.regionalizacao.clusterResult.a = 0;
                    $scope.formData.regionalizacao.clusterResult.b = 0;
                    $scope.formData.regionalizacao.clusterResult.c = 0;
                    $scope.formData.regionalizacao.resultado = {};

                    angular.forEach(dynPolygons, function (value, key) {
                        value.setMap(null);
                    });

                    $scope.fecharTodasInfoWindows();
                    $scope.fecharTodasInfoWindowsMouseOver();
                }

                $scope.atualizarTotalRegistros();
                $scope.atualizarPosicaoMapa('-15.460556', '-55.749722', 5);
                $scope.loadingSearch = false;
            };

            $scope.fecharBoxCount = function () {
                $scope.formData.regionalizacao.clusterResult.visible = false;
            };

            $scope.fecharTodasInfoWindows = function () {
                angular.forEach($scope.inforWindowList, function (value, key) {
                    value.close();
                });
            };

            $scope.fecharTodasInfoWindowsMouseOver = function () {
                angular.forEach($scope.inforWindowMouseOverList, function (value, key) {
                    value.close();
                });
            };

            $scope.clearPolygonRegion = function () {
                angular.forEach(dynPolygonRegion, function (value, key) {
                    value.setMap(null);
                });

                dynPolygonRegion = [];
            };

            $scope.isEmpty = function (obj) {
                return angular.equals({}, obj);
            };

            $scope.linkSaibaMais = function () {
                $window.open('/mapa/downloads/pdf/categorizacao/Perguntas_e_respostas_Mapa_do_Turismo_Brasileiro_2016_01.07.2016.pdf', '_blank');
            };

            $scope.linkPerguntas = function () {
                $window.open('/mapa/downloads/pdf/categorizacao/Perguntas_e_respostas_Categorizacao_2016.pdf', '_blank');
            };

            $scope.pesquisarObrasDeInfraestrutura = function () {
                $scope.loadingSearch = true;
                $scope.formData.obrasInfraestrutura.filtrosSelecionados.nuUf = $scope.formData.obrasInfraestrutura.uf.nuUf;
                if (!$scope.isEmpty($scope.formData.obrasInfraestrutura.municipio) && $scope.formData.obrasInfraestrutura.municipio != null) {
                    $scope.formData.obrasInfraestrutura.filtrosSelecionados.nuLocalidade = $scope.formData.obrasInfraestrutura.municipio.nuLocalidade;
                    //AQUI SHAPE MUNICIPIO
                    $scope.clearPolygonRegion();

                    var parsed = JSON.parse($scope.formData.obrasInfraestrutura.municipio.geoJson)
                    var layer = $scope.parseGeoJsonPaths(parsed);
                    var randomColor = '#' + '3f51b5';

                    var polygon = new google.maps.Polygon({
                        paths: layer,
                        strokeColor: randomColor,
                        strokeOpacity: 0.8,
                        strokeWeight: 2,
                        fillColor: randomColor,
                        fillOpacity: 0.35
                    });

                    polygon.setMap(map);
                    dynPolygonRegion.push(polygon);

                    $scope.atualizarPosicaoMapa($scope.formData.obrasInfraestrutura.municipio.nuLatitude, $scope.formData.obrasInfraestrutura.municipio.nuLongitude, 11);
                } else {
                    $scope.formData.obrasInfraestrutura.filtrosSelecionados.nuLocalidade = null;

                    if (!$scope.isEmpty($scope.formData.obrasInfraestrutura.uf) && $scope.formData.obrasInfraestrutura.uf != null) {
                        //AQUI SHAPE REGIAO
                        $scope.clearPolygonRegion();

                        var parsed = JSON.parse($scope.formData.obrasInfraestrutura.uf.geoJson);
                        var layer = $scope.parseGeoJsonPaths(parsed);
                        var randomColor = '#' + '3f51b5';

                        var polygon = new google.maps.Polygon({
                            paths: layer,
                            strokeColor: randomColor,
                            strokeOpacity: 0.8,
                            strokeWeight: 2,
                            fillColor: randomColor,
                            fillOpacity: 0.35
                        });

                        polygon.setMap(map);
                        dynPolygonRegion.push(polygon);

                        $scope.atualizarPosicaoMapa($scope.formData.obrasInfraestrutura.uf.nuLatitude, $scope.formData.obrasInfraestrutura.uf.nuLongitude, 7);
                    }
                }

                $http({
                    method: 'POST',
                    url: './rest/publico/obras/pesquisa',
                    data: $scope.formData.obrasInfraestrutura.filtrosSelecionados
                })
                    .success(function (data, status, headers, config) {
                        $scope.loadingSearch = false;
                        $scope.dynMarkers = [];
                        $scope.formData.obrasInfraestrutura.resultado = data;

                        angular.forEach(data, function (value, key) {
                            $scope.createPontoNoMapaOB(value);
                        });

                        $scope.markerClusterer.clearMarkers();
                        $scope.markerClusterer = new MarkerClusterer(map, $scope.dynMarkers, {});

                        $scope.atualizarTotalRegistros();
                    })
                    .error(function (data, status, headers, config) {

                    });
            };

            $scope.pesquisarMapaDoTurismo = function () {
                $scope.loadingSearch = true;
                $scope.loadingBox = true;

                angular.forEach(dynPolygons, function (value, key) {
                    value.setMap(null);
                });
                var nuUf = null;
                if ($scope.formData.mapaDoTurismo.regiaoTuristica != null && $scope.formData.mapaDoTurismo.regiaoTuristica.nuUf != undefined) {
                    nuUf = $scope.formData.mapaDoTurismo.regiaoTuristica.nuUf;
                }
                if ($scope.formData.mapaDoTurismo.uf != null && $scope.formData.mapaDoTurismo.uf.nuUf != undefined) {
                    nuUf = $scope.formData.mapaDoTurismo.uf.nuUf;
                }

                $http({
                    method: 'POST',
                    url: './rest/publico/regionalizacao/pesquisar',
                    data: {
                        nuRegiao: $scope.formData.mapaDoTurismo.regiao == null ? null : $scope.formData.mapaDoTurismo.regiao.nuRegiao,
                        nuUf: nuUf,
                        nuLocalidade: $scope.formData.mapaDoTurismo.municipio == null ? null : $scope.formData.mapaDoTurismo.municipio.nuLocalidade,
                        noRegiaoTuristica: $scope.formData.mapaDoTurismo.regiaoTuristica == null ? null : $scope.formData.mapaDoTurismo.regiaoTuristica.noRegiaoTuristica,
                        colCluster: $scope.formData.mapaDoTurismo.cluster
                    }
                })
                    .success(function (data, status, headers, config) {
                        $scope.loadingSearch = false;
                        $scope.limparFormulario('regionalizacao-map');
                        var result = [];

                        var colecaoRegioes = [];
                        var colecaoUfs = [];
                        var colecaoRegioesTuristicas = [];
                        var colecaoMunicipios = [];
                        var qtdMunicipiosRegiao = 0;
                        var qtdRegioesTuristicas = 0;

//					var coresVerdes = ['#2ECC71', '#1BA39C', '#1BBC9B', '#65C6BB', '#68C3A3', '#3FC380', '#66CC99', '#26A65B', '#4ECDC4', '#A2DED0', '#87D37C', '#00B16A', '#1E824C', '#36D7B7', '#019875'];
                        var coresVerdes = ['#4ECDC4', '#A2DED0', '#87D37C', '#90C695', '#26A65B', '#03C9A9', '#68C3A3', '#65C6BB', '#1BBC9B', '#1BA39C',
                            '#66CC99', '#36D7B7', '#C8F7C5', '#86E2D5', '#2ECC71', '#16A085', '#3FC380', '#019875', '#03A678', '#4DAF7C',
                            '#2ABB9B', '#00B16A', '#1E824C', '#049372', '#26C281', '#446CB3', '#4183D7', '#59ABE3', '#81CFE0', '#52B3D9',
                            '#C5EFF7', '#22A7F0', '#3498DB', '#19B5FE', '#336E7B', '#6BB9F0', '#1E8BC3', '#3A539B', '#34495E', '#2574A9',
                            '#2574A9', '#89C4F4', '#4B77BE', '#5C97BF'];
                        var indexCor = 0;

                        angular.forEach(data, function (resultSet, key) {
                            var obj = resultSet;
                            var parsed = JSON.parse(resultSet.geoJson)
                            obj.geoJson = parsed;
                            result.push(obj);

                            var layer = $scope.parseGeoJsonPaths(parsed);
                            var matchColor = null;

                            var colRegioes = _.where(colecaoRegioes, {regiao: resultSet.noRegiao});
                            if (!colRegioes.length) {
                                colecaoRegioes.push({regiao: resultSet.noRegiao});
                            }

                            var colUfs = _.where(colecaoUfs, {uf: resultSet.sgUf});
                            if (!colUfs.length) {
                                colecaoUfs.push({uf: resultSet.sgUf});
                            }

                            var colMunicipios = _.where(colecaoMunicipios, {municipio: resultSet.noMunicipio});
                            if (!colMunicipios.length) {
                                colecaoMunicipios.push({municipio: resultSet.noMunicipio});
                                qtdMunicipiosRegiao++;
                            }

                            if (resultSet.noRegiaoTuristica != 'NA') {
                                var colecao = _.where(colecaoRegioesTuristicas, {
                                    regiao: resultSet.noRegiaoTuristica,
                                    uf: resultSet.nuUf
                                });
                                if (colecao.length) {
                                    var regiaoAdicionada = _.where(colecaoRegioesTuristicas, {regiao: resultSet.noRegiaoTuristica});
                                    matchColor = regiaoAdicionada[0].cor;
                                } else {
                                    if (indexCor == 43) {
                                        indexCor = 0;
                                    }
                                    qtdRegioesTuristicas++;

                                    colecaoRegioesTuristicas.push({
                                        regiao: resultSet.noRegiaoTuristica,
                                        cor: coresVerdes[indexCor],
                                        uf: resultSet.nuUf
                                    });
                                    matchColor = coresVerdes[indexCor];
                                    indexCor++;
                                }
                            }


                            if (resultSet.noRegiaoTuristica == 'NA' || resultSet.noRegiaoTuristica == null || resultSet.noRegiaoTuristica == "") {
                                matchColor = "#CAD3C8";
                                qtdMunicipiosRegiao--;
                            }

                            var polygon = new google.maps.Polygon({
                                paths: layer,
                                strokeColor: matchColor,
                                strokeOpacity: 0.8,
                                strokeWeight: 2,
                                fillColor: matchColor,
                                fillOpacity: 0.8
                            });

                            polygon.setMap(map);
                            dynPolygons.push(polygon);

                            if (resultSet.noRegiaoTuristica != 'NA') {
                                $scope.criarBalaoMapaDoTurismo(obj, polygon);
                            }
                            $scope.loadingBox = false;
                        });

                        $scope.formData.mapaDoTurismo.quadroResumo = {
                            visible: true,
                            macro: $scope.formData.mapaDoTurismo.regiao == null ? 1 : $scope.formData.mapaDoTurismo.regiao.nuRegiao == 5 ? 1 : colecaoRegioes.length,
                            uf: colecaoUfs.length,
                            regioes: qtdRegioesTuristicas,
                            municipios: qtdMunicipiosRegiao
                        };

                        $scope.formData.mapaDoTurismo.resultado = result;
                        $scope.atualizarTotalRegistros();

                        if ($scope.formData.totalRegistros == 0) {
                            $scope.formData.mapaDoTurismo.quadroResumo.visible = false;
                            sweetAlert("Oops...", 'Nenhum resultado encontrado para os filtros de consulta selecionados.', "error");
                            $scope.loadingBox = false;

                        }
                    })
                    .error(function (data, status, headers, config) {
                        alert('Erro ao listar Regionalização');
                        $scope.loadingBox = false;
                    });
            };

            $scope.pesquisarRegionalizacao = function () {
                $scope.loadingSearch = true;
                $scope.loadingBox = true;

                angular.forEach(dynPolygons, function (value, key) {
                    value.setMap(null);
                });
                var nuUf = null;
                if ($scope.formData.regionalizacao.regiaoTuristica != null && $scope.formData.regionalizacao.regiaoTuristica.nuUf != undefined) {
                    nuUf = $scope.formData.regionalizacao.regiaoTuristica.nuUf;
                }
                if ($scope.formData.regionalizacao.uf != null && $scope.formData.regionalizacao.uf.nuUf != undefined) {
                    nuUf = $scope.formData.regionalizacao.uf.nuUf;
                }
                $http({
                    method: 'POST',
                    url: './rest/publico/regionalizacao/pesquisar',
                    data: {
                        nuRegiao: $scope.formData.regionalizacao.regiao == null ? null : $scope.formData.regionalizacao.regiao.nuRegiao,
                        nuUf: nuUf,
                        nuLocalidade: $scope.formData.regionalizacao.municipio == null ? null : $scope.formData.regionalizacao.municipio.nuLocalidade,
                        noRegiaoTuristica: $scope.formData.regionalizacao.regiaoTuristica != null ? $scope.formData.regionalizacao.regiaoTuristica.noRegiaoTuristica : undefined,
                        colCluster: $scope.formData.regionalizacao.cluster
                    }
                })
                    .success(function (data, status, headers, config) {
                        $scope.loadingSearch = false;
                        $scope.limparFormulario('regionalizacao-map');
                        var result = [];

                        $scope.formData.regionalizacao.clusterResult.visible = true;

                        angular.forEach(data, function (resultSet, key) {
                            var obj = resultSet;
                            var parsed = JSON.parse(resultSet.geoJson)
                            obj.geoJson = parsed;
                            result.push(obj);

                            var layer = $scope.parseGeoJsonPaths(parsed);
                            var matchColor = null;
                            switch (resultSet.coCluster) {
                                case '1':
                                    matchColor = "#008000";
                                    if (resultSet.noRegiaoTuristica != 'NA') {
                                        $scope.formData.regionalizacao.clusterResult.a++;
                                    }
                                    break;
                                case '2':
                                    matchColor = "#f1f100";
                                    if (resultSet.noRegiaoTuristica != 'NA') {
                                        $scope.formData.regionalizacao.clusterResult.b++;
                                    }
                                    break;
                                case '3':
                                    matchColor = "#0033CC";
                                    if (resultSet.noRegiaoTuristica != 'NA') {
                                        $scope.formData.regionalizacao.clusterResult.c++;
                                    }
                                    break;
                            }

                            if (resultSet.noRegiaoTuristica == 'NA' || resultSet.noRegiaoTuristica == null || resultSet.noRegiaoTuristica == "") {
                                matchColor = "#CAD3C8";
                            }

                            var polygon = new google.maps.Polygon({
                                paths: layer,
                                strokeColor: matchColor,
                                strokeOpacity: 0.8,
                                strokeWeight: 2,
                                fillColor: matchColor,
                                fillOpacity: 0.8
                            });

                            polygon.setMap(map);
                            dynPolygons.push(polygon);

                            if (resultSet.noRegiaoTuristica != 'NA') {
                                $scope.criarBalaoRegionalizacao(obj, polygon, true);
                            }
                            $scope.loadingBox = false;
                        });


                        $scope.calcularPorcentagensCategorizacao();

                        $scope.formData.regionalizacao.resultado = result;
                        $scope.atualizarTotalRegistros();

                        if ($scope.formData.totalRegistros == 0) {
                            $scope.formData.regionalizacao.clusterResult.visible = false;
                            sweetAlert("Oops...", 'Nenhum resultado encontrado para os filtros de consulta selecionados.', "error");
                            $scope.loadingBox = false;
                        }
                    })
                    .error(function (data, status, headers, config) {
                        alert('Erro ao listar Regionalização');
                        $scope.loadingBox = false;
                    });
            };


            $scope.imprimirRelatorioMapa = function () {
                $window.location = './ImprimirRelatorioMapaServlet?json=' +
                    encodeURI(JSON.stringify({
                        nuRegiao: $scope.formData.mapaDoTurismo.regiao.nuRegiao,
                        nuUf: $scope.formData.mapaDoTurismo.uf.nuUf,
                        nuLocalidade: $scope.formData.mapaDoTurismo.municipio.nuLocalidade,
                        noRegiaoTuristica: $scope.formData.mapaDoTurismo.regiaoTuristica != null ? $scope.formData.mapaDoTurismo.regiaoTuristica.noRegiaoTuristica : undefined
                    })) +
                    '&resumo=' +
                    JSON.stringify({
                        macro: $scope.formData.mapaDoTurismo.quadroResumo.macro,
                        uf: $scope.formData.mapaDoTurismo.quadroResumo.uf,
                        regioes: $scope.formData.mapaDoTurismo.quadroResumo.regioes,
                        municipios: $scope.formData.totalRegistros
                    });

            }

            $scope.anosAtualizacao = [];

            $scope.adicionarAno = function (obj) {
                var array = $scope.anosAtualizacao;
                if (_.contains(array, obj)) {
                    $scope.anosAtualizacao = _.without(array, obj);
                } else {
                    $scope.anosAtualizacao.push(obj);
                }
                $scope.formData.filtroRelatorioQuantitatioMunicipal.anoAtualizacao = $scope.anosAtualizacao;
            };

            $scope.imprimirRelatorioRelatorioAtividadesTuristicas = function () {
                if(Object.keys($scope.formData.filtroRelatorioAtividadeTuristica.uf).length !== 0 && Object.keys($scope.formData.filtroRelatorioAtividadeTuristica.municipio).length !== 0){
                    var uf = $scope.formData.filtroRelatorioAtividadeTuristica.uf;
                    var municipio = $scope.formData.filtroRelatorioAtividadeTuristica.municipio;
                    var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/relatorio-atividade-turistica/"+municipio.nuLocalidade;
                    $window.open(url_sismapa, '_blank');
                }
            };

            $scope.imprimirRelatorioCategorizacaoDetalhadoPdf = function () {
                     if(Object.keys($scope.formData.filtroRelatorioAtividadeTuristica.uf).length !== 0){
                         var sgUf = $scope.formData.filtroRelatorioAtividadeTuristica.uf.sgUf;
                         var nuLocalidade = $scope.formData.filtroRelatorioAtividadeTuristica.municipio?.nuLocalidade || 0;
                         var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/relatorio-categorizacao-detalhado-pdf?sgUf=" + sgUf  + "&nuLocalidade=" +nuLocalidade;
                         $window.open(url_sismapa, '_blank');
                     }
           };

           $scope.imprimirRelatorioCategorizacaoDetalhadoXls = function () {
                    if(Object.keys($scope.formData.filtroRelatorioAtividadeTuristica.uf).length !== 0){
                        var sgUf = $scope.formData.filtroRelatorioAtividadeTuristica.uf.sgUf;
                        var nuLocalidade = $scope.formData.filtroRelatorioAtividadeTuristica.municipio?.nuLocalidade || 0;
                        var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/relatorio-categorizacao-detalhado-xls?sgUf=" + sgUf  + "&nuLocalidade=" +nuLocalidade;
                        $window.open(url_sismapa, '_blank');
                    }
           };

            $scope.imprimirRelatorioMapaQuantitativo = function () {
                $window.location = './ImprimirRelatorioQuantitativoMuniServlet?json=' +
                    encodeURI(JSON.stringify({
                        nuRegiao: $scope.formData.filtroRelatorioQuantitatioMunicipal.regiao == null ? null : $scope.formData.filtroRelatorioQuantitatioMunicipal.regiao.nuRegiao,
                        nuUf: $scope.formData.filtroRelatorioQuantitatioMunicipal.uf == null ? null : $scope.formData.filtroRelatorioQuantitatioMunicipal.uf.nuUf,
                        nuLocalidade: null,
                        noRegiaoTuristica: null,
                        colCluster: [],
                        nuAnos: $scope.formData.filtroRelatorioQuantitatioMunicipal.anoAtualizacao
                    }));
            };




            $scope.limparRelatorioMapaQuantitativo = function () {
                $scope.formData.filtroRelatorioQuantitatioMunicipal.regiao = {};
                $scope.formData.filtroRelatorioQuantitatioMunicipal.uf = {};
                $scope.formData.filtroRelatorio.listaUfs = $scope.formData.listaUfs;
                $scope.formData.filtroRelatorioQuantitatioMunicipal.anoAtualizacao = null;
                $scope.formData.filtroRelatorioInseridos.regiao = {};
                $scope.formData.filtroRelatorioInseridos.anoInicial = {};
                $scope.formData.filtroRelatorioInseridos.anoFinal = {};

                $scope.formData.filtroRelatorioInseridos.uf = {};

                $scope.anosAtualizacao = [];

                $('.checka').each(
                    function () {
                        if ($(this).prop("checked"))
                            $(this).prop("checked", false);
                    }
                );
            };
                $scope.limparRelatorioAtividadesTuristicas = function () {
                    $scope.formData.filtroRelatorioAtividadeTuristica.listaLocalidades = {};
                    $scope.formData.filtroRelatorioAtividadeTuristica.municipio = {};
                    $scope.formData.filtroRelatorioAtividadeTuristica.uf = {};
                };

            $scope.limparRelatorioMapaInserido = function () {
                $scope.formData.filtroRelatorioInseridos.regiao = {};
                $scope.formData.filtroRelatorioInseridos.uf = {};
                $scope.formData.filtroRelatorio.listaUfs = $scope.formData.listaUfs;
                $scope.formData.filtroRelatorioInseridos.anoInicial = {};
                $scope.formData.filtroRelatorioInseridos.anoFinal = {};
                $scope.formData.filtroRelatorioInseridos.cluster = [];
                $('.checka').each(
                    function () {
                        if ($(this).prop("checked"))
                            $(this).prop("checked", false);
                    }
                );
            };

            $scope.imprimirRelatorioMunicipiosInseridos = function () {
                var valid = true;
                if (jQuery.isEmptyObject($scope.formData.filtroRelatorioInseridos.anoInicial)) {
                    sweetAlert("Campo obrigatório", 'Ano inicial não preenchido', "error");
                    valid = false;
                    return;
                }
                if (jQuery.isEmptyObject($scope.formData.filtroRelatorioInseridos.anoFinal)) {
                    sweetAlert("Campo obrigatório", 'Ano final não preenchido', "error");
                    valid = false;
                    return;
                }
                if ($scope.formData.filtroRelatorioInseridos.anoInicial < $scope.formData.filtroRelatorioInseridos.anoFinal) {
                    $window.location = './ImprimirRelatorioMunicipioInseridos?json=' +
                        encodeURI(JSON.stringify({
                            nuRegiao: $scope.formData.filtroRelatorioInseridos.regiao == null ? null : $scope.formData.filtroRelatorioInseridos.regiao.nuRegiao,
                            nuUf: $scope.formData.filtroRelatorioInseridos.uf == null ? null : $scope.formData.filtroRelatorioInseridos.uf.nuUf,
                            anoInicial: $scope.formData.filtroRelatorioInseridos.anoInicial,
                            anoFinal: $scope.formData.filtroRelatorioInseridos.anoFinal,
                            colCluster: $scope.formData.filtroRelatorioInseridos.cluster == null ? [] : $scope.formData.filtroRelatorioInseridos.cluster,

                        }));
                } else {
                    sweetAlert("Ano inválido", 'Ano Final não pode ser inferior ao Ano Inicial', "error");
                }
            };

            $scope.imprimirRelatorioMunicipioCategoria = function () {
                var valid = true;
                if (jQuery.isEmptyObject($scope.formData.filtroRelatorioInseridos.anoInicial)) {
                    sweetAlert("Campo obrigatório", 'Ano inicial não preenchido', "error");
                    valid = false;
                    return;
                }
                if (jQuery.isEmptyObject($scope.formData.filtroRelatorioInseridos.anoFinal)) {
                    sweetAlert("Campo obrigatório", 'Ano final não preenchido', "error");
                    valid = false;
                    return;
                }
                if ($scope.formData.filtroRelatorioInseridos.anoInicial < $scope.formData.filtroRelatorioInseridos.anoFinal) {
                    $window.location = './ImprimirRelatorioMunicipioCategoria?json=' +
                        encodeURI(JSON.stringify({
                            nuRegiao: $scope.formData.filtroRelatorioInseridos.regiao == null ? null : $scope.formData.filtroRelatorioInseridos.regiao.nuRegiao,
                            nuUf: $scope.formData.filtroRelatorioInseridos.uf == null ? null : $scope.formData.filtroRelatorioInseridos.uf.nuUf,
                            anoInicial: $scope.formData.filtroRelatorioInseridos.anoInicial,
                            anoFinal: $scope.formData.filtroRelatorioInseridos.anoFinal,
                            colCluster: []
                        }));
                } else {
                    sweetAlert("Ano inválido", 'Ano Final não pode ser inferior ao Ano Inicial', "error");
                }
            };

            $scope.imprimirRelatorioMapaQuantitativoRegioes = function () {
                var valid = true;
                if (jQuery.isEmptyObject($scope.formData.filtroRelatorioInseridos.anoInicial)) {
                    sweetAlert("Campo obrigatório", 'Ano inicial não preenchido', "error");
                    valid = false;
                    return;
                }
                if (jQuery.isEmptyObject($scope.formData.filtroRelatorioInseridos.anoFinal)) {
                    sweetAlert("Campo obrigatório", 'Ano final não preenchido', "error");
                    valid = false;
                    return;
                }
                if ($scope.formData.filtroRelatorioInseridos.anoInicial < $scope.formData.filtroRelatorioInseridos.anoFinal) {
                    $window.location = './ImprimirRelatorioQuantitativoRegionalServlet?json=' +
                        encodeURI(JSON.stringify({
                            nuRegiao: $scope.formData.filtroRelatorioInseridos.regiao == null ? null : $scope.formData.filtroRelatorioInseridos.regiao.nuRegiao,
                            nuUf: $scope.formData.filtroRelatorioInseridos.uf == null ? null : $scope.formData.filtroRelatorioInseridos.uf.nuUf,
                            anoInicial: $scope.formData.filtroRelatorioInseridos.anoInicial,
                            anoFinal: $scope.formData.filtroRelatorioInseridos.anoFinal,
                            colCluster: [],

                        }));
                } else {
                    sweetAlert("Ano inválido", 'Ano Final não pode ser inferior ao Ano Inicial', "error");
                }
            };

                $scope.imprimirRelatorioCategorizacao = function () {

                    var nuRegiao = $scope.formData.regionalizacao.regiao != null ? $scope.formData.regionalizacao.regiao.nuRegiao : null;
                    var sgUf = $scope.formData.regionalizacao.uf != null ? $scope.formData.regionalizacao.uf.sgUf : null;
                    var nuLocalidade = $scope.formData.regionalizacao.municipio != null ? $scope.formData.regionalizacao.municipio.nuLocalidade : null;
                    var noRegiaoTuristica = $scope.formData.regionalizacao.regiaoTuristica != null ? $scope.formData.regionalizacao.regiaoTuristica.id : null;
                    var colCluster = $scope.formData.regionalizacao.cluster;

                    if(nuRegiao != null){

                        var temParametro = false;
                        var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/relatorio-categorizacao-simplificado-pdf?";
                        if(nuRegiao != null){
                            url_sismapa += "nuRegiao="+nuRegiao;
                            temParametro = true;
                        }
                        if(sgUf != null){
                            if(temParametro == true){
                                url_sismapa += "&sgUf="+sgUf;
                            }else{
                                url_sismapa += "sgUf="+sgUf;
                                temParametro = true;
                            }
                        }
                        if(nuLocalidade != null){
                            if(temParametro == true){
                                url_sismapa += "&nuLocalidade="+nuLocalidade;
                            }else{
                                url_sismapa += "nuLocalidade="+nuLocalidade;
                                temParametro = true;
                            }
                        }
                        if(noRegiaoTuristica != null){
                            if(temParametro == true){
                                url_sismapa += "&noRegiaoTuristica="+noRegiaoTuristica;
                            }else{
                                url_sismapa += "noRegiaoTuristica="+noRegiaoTuristica;
                                temParametro = true;
                            }
                        }
                        if(colCluster != ""){
                            if(temParametro == true){
                                url_sismapa += "&colCluster="+colCluster;
                            }else{
                                url_sismapa += "colCluster="+colCluster;
                            }
                        }

                        $window.open(url_sismapa, '_blank');

                    } else {
                        sweetAlert("Filtro inválido", 'É Necessário selecionar pelo menos o filtro de Macroregião', "error");
                    }

                };


            $scope.imprimirRelatorioCategorizacaoXls = function () {

                var nuRegiao = $scope.formData.regionalizacao.regiao != null ? $scope.formData.regionalizacao.regiao.nuRegiao : null;
                var sgUf = $scope.formData.regionalizacao.uf != null ? $scope.formData.regionalizacao.uf.sgUf : null;
                var nuLocalidade = $scope.formData.regionalizacao.municipio != null ? $scope.formData.regionalizacao.municipio.nuLocalidade : null;
                var noRegiaoTuristica = $scope.formData.regionalizacao.regiaoTuristica != null ? $scope.formData.regionalizacao.regiaoTuristica.id : null;
                var colCluster = $scope.formData.regionalizacao.cluster;

                if(nuRegiao != null){
                    var temParametro = false;
                    var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/relatorio-categorizacao-simplificado-xls?";
                    if(nuRegiao != null){
                        url_sismapa += "nuRegiao="+nuRegiao;
                        temParametro = true;
                    }
                    if(sgUf != null){
                        if(temParametro == true){
                            url_sismapa += "&sgUf="+sgUf;
                        }else{
                            url_sismapa += "sgUf="+sgUf;
                            temParametro = true;
                        }
                    }
                    if(nuLocalidade != null){
                        if(temParametro == true){
                            url_sismapa += "&nuLocalidade="+nuLocalidade;
                        }else{
                            url_sismapa += "nuLocalidade="+nuLocalidade;
                            temParametro = true;
                        }
                    }
                    if(noRegiaoTuristica != null){
                        if(temParametro == true){
                            url_sismapa += "&noRegiaoTuristica="+noRegiaoTuristica;
                        }else{
                            url_sismapa += "noRegiaoTuristica="+noRegiaoTuristica;
                            temParametro = true;
                        }
                    }
                    if(colCluster != ""){
                        if(temParametro == true){
                            url_sismapa += "&colCluster="+colCluster;
                        }else{
                            url_sismapa += "colCluster="+colCluster;
                        }
                    }

                    $window.open(url_sismapa, '_blank');
                } else {
                    sweetAlert("Filtro inválido", 'É Necessário selecionar pelo menos o filtro de Macroregião', "error");
                }

            };

            $scope.imprimirRelatorioAtividadesTuristicasXls = function () {
                if(Object.keys($scope.formData.filtroRelatorioAtividadeTuristicaXls.uf).length !== 0) {
                    var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/relatorio-atividade-turistica-xls/" + $scope.formData.filtroRelatorioAtividadeTuristicaXls.uf.sgUf;
                    $window.open(url_sismapa, '_blank');
                }
            };

            $scope.exportarArquivoFromSismapa = function (metodo,url, objetoConsulta, tipoarquivo, nomeArquivo) {
                var mensagemSucesso = 'Relatório gerado com sucesso!'
                var mensagemErro ='Ocorreu um erro ao gerar o relatório!'
                $http({
                    url : url,
                    method :(metodo=='POST' || metodo=='get')?'POST':'GET',
                    data : (metodo=='POST' || metodo=='post')? objetoConsulta:'',
                    params :(metodo=='GET' || metodo=='get')? objetoConsulta:'',
                    headers : {
                        'Content-type' : 'application/json',
                    },
                    responseType : 'arraybuffer'
                }).then(function(data, status, headers, config) {
                    var file = new Blob([data.data], {type : tipoarquivo});
                    var fileURL = URL.createObjectURL(file);
                    var a         = document.createElement('a');
                    a.href        = fileURL;
                    a.target      = '_blank';
                    a.download    = nomeArquivo;
                    document.body.appendChild(a);
                    a.click();

                }, function(erro) {
                    console.log(erro);
                })

            }

            $scope.calcularPorcentagensCategorizacao = function () {
                var total = $scope.formData.regionalizacao.clusterResult.a + $scope.formData.regionalizacao.clusterResult.b + $scope.formData.regionalizacao.clusterResult.c;

                $scope.formData.regionalizacao.clusterResult.ap = (($scope.formData.regionalizacao.clusterResult.a * 100) / total).toPrecision(3);
                $scope.formData.regionalizacao.clusterResult.bp = (($scope.formData.regionalizacao.clusterResult.b * 100) / total).toPrecision(3);
                $scope.formData.regionalizacao.clusterResult.cp = (($scope.formData.regionalizacao.clusterResult.c * 100) / total).toPrecision(3);
            };

            $scope.pesquisarIndiceCompetitividade = function () {
                $scope.loadingSearch = true;

                $http({
                    method: 'POST',
                    url: './rest/publico/regionalizacao/pesquisar/indices',
                    data: {
                        inCapital: $scope.formData.indiceCompetitividade.inCapital,
                        nuUf: $scope.formData.indiceCompetitividade.uf.nuUf,
                        nuLocalidade: $scope.formData.indiceCompetitividade.municipio.nuLocalidade
                    }
                })
                .success(function (data, status, headers, config) {
                    $scope.loadingSearch = false;
                    $scope.limparFormulario('indiceCompetitividade-map');
                    var result = [];

                    angular.forEach(data, function (resultSet, key) {
                        var obj = resultSet;
                        var parsed = JSON.parse(resultSet.geoJson)
                        obj.geoJson = parsed;
                        result.push(obj);

                        var layer = $scope.parseGeoJsonPaths(parsed);

                        var polygon = new google.maps.Polygon({
                            paths: layer,
                            strokeColor: '#7BB9E9',
                            strokeOpacity: 0.8,
                            strokeWeight: 2,
                            fillColor: '#7BB9E9',
                            fillOpacity: 0.35
                        });

                        polygon.setMap(map);
                        dynPolygons.push(polygon);

                        $scope.criarBalaoIndiceCompetitividade(obj, polygon);
                    });

                    $scope.formData.indiceCompetitividade.resultado = result;
                    $scope.atualizarTotalRegistros();

                    if (!$scope.isEmpty($scope.formData.indiceCompetitividade.uf) && $scope.formData.indiceCompetitividade.uf != null) {
                        $scope.atualizarPosicaoMapa($scope.formData.indiceCompetitividade.uf.nuLatitude, $scope.formData.indiceCompetitividade.uf.nuLongitude, 7);
                    }
                })
                .error(function (data, status, headers, config) {
                    alert('Erro ao listar Regionalização');
                });
            };

            $scope.setInCapitais = function () {
                $scope.formData.indiceCompetitividade.listaLocalidades = {};
                $scope.formData.indiceCompetitividade.municipio = {};

                $http({
                    method: 'GET',
                    url: './rest/publico/regionalizacao/listar/localidades',
                    params: {
                        nuUf: $scope.formData.indiceCompetitividade.uf.nuUf,
                        inCapital: $scope.formData.indiceCompetitividade.inCapital
                    }
                })
                .success(function (data, status, headers, config) {
                    $scope.formData.indiceCompetitividade.listaLocalidades = data;
                })
                .error(function (data, status, headers, config) {
                    alert('Erro ao buscar as Localidades por UF');
                });
            };

            $scope.parseGeoJsonPaths = function (shape) {
                var layer = [];

                angular.forEach(shape.coordinates, function (nivel0, key) {
                    var layer0 = [];

                    angular.forEach(nivel0, function (nivel1, key) {
                        var layer1 = [];

                        angular.forEach(nivel1, function (nivel2, key) {
                            if (nivel2 != null) {
                                var lat = null;
                                var lng = null;

                                angular.forEach(nivel2, function (coord, key) {
                                    if (key == 0) {
                                        lng = coord;
                                    }

                                    if (key == 1) {
                                        lat = coord;
                                    }
                                });

                                layer1.push(new google.maps.LatLng(lat, lng));
                            }
                        });

                        layer.push(layer1);
                    });

                });

                return layer;
            };

            $scope.pesquisarTurismoAcessivel = function () {
                $scope.loadingSearch = true;
                $http({
                    method: 'POST',
                    url: './rest/publico/turismoAcessivel/pesquisa',
                    data: {
                        nuUf: $scope.formData.turismoAcessivel.uf.nuUf,
                        noUf: $scope.formData.turismoAcessivel.uf.noUf,
                        nuLocalidade: $scope.formData.turismoAcessivel.municipio.nuLocalidade,
                        noLocalidade: $scope.formData.turismoAcessivel.municipio.noLocalidade,
                        nuCategoria: $scope.formData.turismoAcessivel.categoria.nuCategoria,
                        inAuditivo: $scope.formData.turismoAcessivel.inAuditivo,
                        inFisica: $scope.formData.turismoAcessivel.inFisica,
                        inMobilidade: $scope.formData.turismoAcessivel.inMobilidade,
                        inVisual: $scope.formData.turismoAcessivel.inVisual
                    }
                })
                    .success(function (data, status, headers, config) {
                        $scope.loadingSearch = false;
                        $scope.dynMarkers = [];

                        $scope.formData.turismoAcessivel.resultado = data.lista;
                        $scope.atualizarPosicaoMapa(data.latitude, data.longitude, data.zoom);
                        $scope.atualizarTotalRegistros();

                        angular.forEach(data.lista, function (value, key) {
                            $scope.createPontoNoMapaTA(value);
                        });
                        $scope.markerClusterer.clearMarkers();
                        $scope.markerClusterer = new MarkerClusterer(map, $scope.dynMarkers, {});
                    })
                    .error(function (data, status, headers, config) {
                        alert('Erro ao pesquisar no Turismo Acess�vel');
                    });
            };

            $scope.$on('mapInitialized', function (event, evtMap) {
                map = evtMap;
                map.options = {mapTypeId: google.maps.MapTypeId.HYBRID};
                $scope.markerClusterer = new MarkerClusterer(map, $scope.dynMarkers, {});
            });

            $scope.$on('zoom_changed', function (event, evtMap) {
                map = evtMap;
            });

            $scope.atualizarPosicaoMapa = function (lat, lng, zoom) {
                map.setCenter(new google.maps.LatLng(lat, lng));
                map.setZoom(zoom);
            };

            $scope.setarAeroportosNoMapa = function (obj) {
                var image = 'assets/images/ico_airplane.png';
                var marker = new google.maps.Marker(
                    {
                        map: $scope.map,
                        position: new google.maps.LatLng(obj.nuLatitude, obj.nuLongitude),
                        icon: image,
                        title: obj.noAeroporto
                    }
                );

                $scope.dynMarkers.push(marker);
            };

            $scope.setarClusterCategorizacao = function (obj) {
                var lista = $scope.formData.regionalizacao.cluster

                if (_.contains(lista, obj)) {
                    $scope.formData.regionalizacao.cluster = _.without(lista, obj);
                } else {
                    $scope.formData.regionalizacao.cluster.push(obj);
                }
            };

            $scope.setarClusterRelatorio = function (obj) {
                var lista = $scope.formData.filtroRelatorioInseridos.cluster

                if (_.contains(lista, obj)) {
                    $scope.formData.filtroRelatorioInseridos.cluster = _.without(lista, obj);
                } else {
                    $scope.formData.filtroRelatorioInseridos.cluster.push(obj);
                }
            };

            $scope.createPontoNoMapaTA = function (info) {
                var infoWindow = new google.maps.InfoWindow();
                var image = 'assets/images/gps-mark-ta.png';
                var marker = new google.maps.Marker(
                    {
                        map: $scope.map,
                        animation: google.maps.Animation.DROP,
                        position: new google.maps.LatLng(info.nuLatitude, info.nuLongitude),
                        icon: image,
                        title: info.noEstabelecimento
                    }
                );

                marker.content = '<div class="git-map-baloon">' +
                    '<h2 class="tit-balao">' + marker.title + '</h2>' +
                    '<hr/>' +

                    '<ul class="git-map-list-unstyled" style="padding-left:0px; width:200px;">' +
                    '<li>' +
                    info.txEndereco +
                    '</li>' +
                    '<li>' +
                    'CEP: ' + info.coCep + " - " + info.sgUf +
                    '</li>';

                if (info.txTelefone != null) {
                    marker.content = marker.content +
                        '<li>' +
                        'Tel: ' + info.txTelefone +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        'Tel: N&atilde;o informado' +
                        '</li>';
                }

                if (info.txEmail != null) {
                    marker.content = marker.content +
                        '<li>' +
                        'E-mail: ' + info.txEmail +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        'E-mail: N&atilde;o informado' +
                        '</li>';
                }

                if (info.txSite != null) {
                    marker.content = marker.content +
                        '<li>' +
                        'Site: <a href="' + info.txSite + '" target="_blank">' + info.txSite + '</a>' +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        'Site: N&atilde;o informado' +
                        '</li>';
                }

                marker.content = marker.content +
                    '</ul>' +

                    '<ul class="git-map-list-unstyled" style="padding-left:0px;">';

                if (info.persAuditivoNota != null) {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/auditivo-mini.png"/></td><td><div style="margin-left:5px;">' + info.persAuditivoQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota ' + info.persAuditivoNota + '</div></td></tr></table>' +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/auditivo-mini-pnb.png"/></td><td><div style="margin-left:5px;">' + info.persAuditivoQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota 0</div></td></tr></table>' +
                        '</li>';
                }

                if (info.persFisicaNota != null) {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/fm-mini.png"/></td><td><div style="margin-left:5px;">' + info.persFisicaQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota ' + info.persFisicaNota + '</div></td></tr></table>' +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/fm-mini-pnb.png"/></td><td><div style="margin-left:5px;">' + info.persFisicaQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota 0</div></td></tr></table>' +
                        '</li>';
                }

                if (info.persMobilidadeNota != null) {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/motora-mini.png"/></td><td><div style="margin-left:5px;">' + info.persMobilidadeQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota ' + info.persMobilidadeNota + '</div></td></tr></table>' +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/motora-mini-pnb.png"/></td><td><div style="margin-left:5px;">' + info.persMobilidadeQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota 0</div></td></tr></table>' +
                        '</li>';
                }

                if (info.persVisualNota != null) {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/visual-mini.png"/></td><td><div style="margin-left:5px;">' + info.persVisualQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota ' + info.persVisualNota + '</div></td></tr></table>' +
                        '</li>';
                } else {
                    marker.content = marker.content +
                        '<li>' +
                        '<table><tr><td><img src="assets/images/visual-mini-pnb.png"/></td><td><div style="margin-left:5px;">' + info.persVisualQtsAvaliacoes + ' avalia&ccedil;&otilde;es - nota 0</div></td></tr></table>' +
                        '</li>';
                }

                marker.content = marker.content +
                    '<ul>' +

                    '</div>';

                /*google.maps.event.addListener(marker, 'click', function(){
                    infoWindow.setContent('<h2>' + marker.title + '</h2>' + marker.content);
                    infoWindow.open($scope.map, marker);
                });*/
                google.maps.event.addListener(marker, 'click', function () {
                    var infoBox = new InfoBox({
                        latlng: this.getPosition(),
                        map: $scope.map,
                        content: marker.content,
                        width: 320,
                        height: 'auto'
                    });
                });

                $scope.dynMarkers.push(marker);

            };

            $scope.createPontoNoMapaOB = function (info) {
                var infoWindow = new google.maps.InfoWindow();
                var image = 'assets/images/gps-mark-ob.png';
                if (info.inDestaque) {
                    image = 'assets/images/gps-mark-ob-destak.png';
                }
                var marker = new google.maps.Marker(
                    {
                        map: $scope.map,
                        animation: google.maps.Animation.DROP,
                        position: new google.maps.LatLng(info.nuLatitude, info.nuLongitude),
                        icon: image,
                        title: info.noObjeto
                    }
                );

                marker.content = '<div class="git-map-baloon balao">' +
                    '<h2 class="tit-balao">' + marker.title + " - " + info.nuAno + '</h2>' +
                    '<hr/>' +
                    '<ul class="list-unstyled git-map-list-ul">';

                if (info.colContratoDTO.length > 0) {
                    marker.content = marker.content +
                        '<li>' +
                        '<label class="git-map-list-label">Contratos – Situação da Obra – Desempenho Físico</label>';
                    angular.forEach(info.colContratoDTO, function (value, key) {
                        marker.content = marker.content + '<span class="git-map-list-span ';
                        if (key > 0) {
                            marker.content = marker.content + 'git-map-list-span-reset ';
                        }
                        if (key == 0) {
                            marker.content = marker.content + 'git-map-list-span-destak ';
                        }
                        marker.content = marker.content + '"><a href="http://siacor.turismo.gov.br/siacor/contrato/' + value.nuContrato + '" target="_blank">' + value.nuContrato + ' - ' + value.noSituacaoObra + ' - ' + value.nuPercentualRealizado + '%' + '</a></span><br/>';
                    });
                    marker.content = marker.content +
                        '</li>';
                }

                marker.content = marker.content +
                    '<li>' +
                    '<label class="git-map-list-label">Proposta SICONV</label> <span class="git-map-list-span"> ' + info.nuProposta + '</span>' +
                    '</li>' +
                    '<li>' +
                    '<label class="git-map-list-label">Localidade</label> <span class="git-map-list-span">' + info.noLocalidade + ' / ' + info.sgUf + '</span>' +
                    '</li>' +
                    '<li>' +
                    '<label class="git-map-list-label">Tomador</label> <span class="git-map-list-span">' + info.noTomador + '</span>' +
                    '</li>' +
                    '<li>' +
                    '<label class="git-map-list-label">Situção do Contrato</label> <span class="git-map-list-span">' + info.noSituacaoContrato + '</span>' +
                    '</li>' +
                    //				'<li>' +
                    //				'<label class="git-map-list-label">Saiba mais</label> <span class="git-map-list-span"><a href="http://repasse.mtur.gov.br/" target="_blank">DETALHE DA OBRA</a></span>' +
                    //				'</li>' +
                    '<li>' +
                    '<br/>' +
                    '<table>' +
                    '<tr>' +
                    '<td class="git-map-num-box">' +
                    '<label>' + CurrencyFormat(info.nuVlrRepasse) + '</label>' +
                    '<div>Valor Repasse</div>' +

                    '</td>' +
                    '<td class="git-map-num-box">' +
                    '<label>' + CurrencyFormat(info.nuVlrLiberado) + '</label>' +
                    '<div>Valor Liberado</div>' +
                    '</td>' +
                    '</tr>' +
                    '</table>' +
                    '</li>';

                marker.content = marker.content +
                    '<ul>' +
                    '</div>';

//            google.maps.event.addListener(marker, 'click', function(){
//                infoWindow.setContent('<h2 class="tit-balao">' + marker.title + '</h2>' + marker.content);
//                infoWindow.open($scope.map, marker);
//            });
                google.maps.event.addListener(marker, 'click', function () {
                    var infoBox = new InfoBox({
                        latlng: this.getPosition(),
                        map: $scope.map,
                        content: marker.content,
                        width: 390,
                        height: 'auto'
                    });
                });


                $scope.dynMarkers.push(marker);
            };

            function carregaBotoesBaloes(obj, showBtnConhecaCategorizacao) {
                var html = '<div style="width:280px; line-height: 1.35; overflow: hidden; white-space: nowrap;">';

                //Dados do Municipio
                html += '<strong>' + obj.noRegiaoTuristica + '</strong><br/>' + obj.noMunicipio + ' / ' + obj.sgUf + '<br/>' + $scope.categorias.filter(c => c.value === obj.coCluster).map(c => c.name)[0] + '<br/>';

                //Btn Certificado
                html += '<button type="button" id="btnRelatorio" class="btn btn-primary btn-xs git-btn-modal-mapa">' + 'Emitir Certificado' +'</button>' + '<br/>';
                //Btn Certificado Conselho
                if(obj.flSituacaoConselho === true){
                    html += '<button type="button" id="btnCertificadoConselho" class="btn btn-primary btn-xs git-btn-modal-mapa">' + 'Certificado Conselho' + '</button>' + '<br/>';
                }

                //Btn Certificado Igr
                if(obj.coCNPJInstancia != "" && obj.coCNPJInstancia != null){
                    html += '<button type="button" id="btnCertificadoInstancia" class="btn btn-primary btn-xs git-btn-modal-mapa"> Certidão Instância</button>' + '<br/>';
                }

                if(showBtnConhecaCategorizacao){
                    html += '<a id="btnConhecaCategorizacao" class="btn btn-material-lightblue btn-xs git-btn-modal-mapa" href="'+$scope.enviroment_url_qlik_dashboard+'" target="_blank">' + 'CONHEÇA A CATEGORIZAÇÃO DO SEU <BR/>MUNICÍPIO, <u>CLICANDO AQUI!</u>' +'</a>';
                }

                html += '</div>'
                return {
                    html: html,
                    obj: obj,
                    dadosInstancia: obj.coCNPJInstancia
                }
            }

            $scope.criarBalaoMapaDoTurismo = function(obj, polygon, showBtnConhecaCategorizacao = false){
                var contentString = null;
                var contentMouseOverString = null;
                var myLatlng =  new google.maps.LatLng(obj.nuLatitude, obj.nuLongitude);
                var map = $scope.map;
                map.setCenter(myLatlng);
                map.setZoom(7);

                contentString = carregaBotoesBaloes(obj, showBtnConhecaCategorizacao);
                contentMouseOverString =  '<div style="width:280px; line-height: 1.35; overflow: hidden; white-space: nowrap;">' +
                                          '   <strong>' + obj.noRegiaoTuristica + '</strong><br/>' + obj.noMunicipio + ' / ' + obj.sgUf + '<br/>' + $scope.categorias.filter(c => c.value === obj.coCluster).map(c => c.name)[0] + '<br/></div>';
                var infowindow = new google.maps.InfoWindow({
                    content: contentString.html,
                    minWidth: 260,
                    maxWidth: 340,
                    minHeight: 160,
                    maxHeight: 340
                });



                google.maps.event.addListener(polygon, 'click', function() {
                    $scope.fecharTodasInfoWindows();
                    $scope.fecharTodasInfoWindowsMouseOver();

                    infowindow.setPosition(myLatlng);
                    infowindow.open(map);
                    $timeout( function(){
                        document.getElementById("btnRelatorio").addEventListener("click", function(){
                            var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/certificado-municipio/"+obj.nuMunicipioIbge;
                            $window.open(url_sismapa, '_blank')
                        });

                        if (document.getElementById("btnCertificadoConselho")){
                            document.getElementById("btnCertificadoConselho").addEventListener("click", function(){
                                var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/certificado-conselho-municipio/"+obj.nuMunicipioIbge;
                                $window.open(url_sismapa, '_blank')
                            });
                        }
                        if (document.getElementById("btnCertificadoInstancia")){
                            document.getElementById("btnCertificadoInstancia").addEventListener("click", function(){
                                var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/certificado-instancia-municipio/"+obj.nuMunicipioIbge;
                                $window.open(url_sismapa, '_blank')
                            });
                        }
                    }, 500);
                });

                var infowindowMouseOver = new google.maps.InfoWindow({
                    content: contentMouseOverString,
                    minWidth: 260,
                    maxWidth: 340,
                    minHeight: 160,
                    maxHeight: 340
                });

                google.maps.event.addListener(polygon, 'mouseover', function () {
                    $scope.fecharTodasInfoWindows();
                    $scope.fecharTodasInfoWindowsMouseOver();

                    infowindowMouseOver.setPosition(myLatlng);
                    infowindowMouseOver.open(map);

                    $timeout( function(){
                        infowindowMouseOver.close();
                    }, 3000);
                });

                google.maps.event.addListener(polygon, 'mouseout', function () {
                    $scope.fecharTodasInfoWindowsMouseOver();
                });

                $scope.inforWindowList.push(infowindow);
                $scope.inforWindowMouseOverList.push(infowindowMouseOver);
            };

            $scope.criarBalaoRegionalizacao = function (obj, polygon, showBtnConhecaCategorizacao) {

                var contentString = null;
                var contentMouseOverString = null;
                var myLatlng = new google.maps.LatLng(obj.nuLatitude, obj.nuLongitude);
                var map = $scope.map;
                map.setCenter(myLatlng);
                map.setZoom(7);
                        contentString = carregaBotoesBaloes(obj, showBtnConhecaCategorizacao);
                        contentMouseOverString =  '<div style="width:280px; line-height: 1.35; overflow: hidden; white-space: nowrap;">' +
                                                  '   <strong>' + obj.noRegiaoTuristica + '</strong><br/>' + obj.noMunicipio + ' / ' + obj.sgUf + '<br/>' + $scope.categorias.filter(c => c.value === obj.coCluster).map(c => c.name)[0] + '<br/></div>';
                        contentString.html = contentString.html;

                        var infowindow = new google.maps.InfoWindow({
                            content: contentString.html,
                            minWidth: 260,
                            maxWidth: 340,
                            minHeight: 160,
                            maxHeight: 400
                        });

                        google.maps.event.addListener(polygon, 'click', function () {
                            $scope.fecharTodasInfoWindows();
                            $scope.fecharTodasInfoWindowsMouseOver();

                            infowindow.setPosition(myLatlng);
                            infowindow.open(map);

                            $timeout( function(){
                                document.getElementById("btnRelatorio").addEventListener("click", function(){
                                    var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/certificado-municipio/"+obj.nuMunicipioIbge;
                                    $window.open(url_sismapa, '_blank')
                                });

                                if (document.getElementById("btnCertificadoConselho")){
                                    document.getElementById("btnCertificadoConselho").addEventListener("click", function(){
                                        var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/certificado-conselho-municipio/"+obj.nuMunicipioIbge;
                                        $window.open(url_sismapa, '_blank')
                                    });
                                }

                                if (document.getElementById("btnCertificadoInstancia")){
                                    document.getElementById("btnCertificadoInstancia").addEventListener("click", function(){
                                        var url_sismapa = $scope.enviroment_url_rel+"/api/public/relatorio/certificado-instancia-municipio/"+obj.nuMunicipioIbge;
                                        $window.open(url_sismapa, '_blank')
                                    });
                                }
                            }, 500);
                        });

                        var infowindowMouseOver = new google.maps.InfoWindow({
                            content: contentMouseOverString,
                            minWidth: 260,
                            maxWidth: 340,
                            minHeight: 160,
                            maxHeight: 340
                        });

                        google.maps.event.addListener(polygon, 'mouseover', function () {
                            $scope.fecharTodasInfoWindows();
                            $scope.fecharTodasInfoWindowsMouseOver();

                            infowindowMouseOver.setPosition(myLatlng);
                            infowindowMouseOver.open(map);
                            $timeout( function(){
                                infowindowMouseOver.close();
                            }, 3000);
                        });

                        google.maps.event.addListener(polygon, 'mouseout', function () {
                            $scope.fecharTodasInfoWindowsMouseOver();
                        });

                        $scope.inforWindowList.push(infowindow);
                        $scope.inforWindowMouseOverList.push(infowindowMouseOver);
            };


            $scope.criarBalaoIndiceCompetitividade = function (obj, polygon) {
                var content = null;

                content = '<div class="git-map-baloon balao">' +
                    '<h2 class="tit-balao-iw" style="margin-top: 0px; margin-bottom: 0px;">' + obj.noLocalidade + '</h2>' +
                    '<hr style="margin-top: 10px; margin-bottom: 10px;"/>' +
                    '<div id="chart-' + obj.nuIndiceGeral + '" style="height:250px; width:400px"></div>' +
                    //        	document.getElementById("chart-" + obj.nuIndiceCompetitividade).innerHTML +
                    '<hr/>' +
                    '<ul class="list-unstyled git-map-list-ul">' +
                    '<li>' +
                    '<label class="git-map-list-label-iw">Relatório de respostas dos destinos</label>' +
                    '<span class="git-map-list-span-iw"><a href="/git/downloads/indices/' + obj.nuAno + '_' + obj.noArquivo + '.pdf" target="_blank">' + obj.nuAno + '</a></span><br/>';
                if (obj.colCompetitividadeDTO.length > 0) {
                    angular.forEach(obj.colCompetitividadeDTO, function (value, key) {
                        if (value.noArquivo != null) {
                            content = content + '<span class="git-map-list-span-iw" style="margin-top:0px;"><a href="/git/downloads/indices/' + value.nuAno + '_' + value.noArquivo + '.pdf" target="_blank">' + value.nuAno + '</a></span><br/>';
                        }
                    });
                }
                content = content +
                    '</li>' +
                    '</ul>';

                var arrayAno = [];
                var arrayIndices = [];
                arrayAno.push(obj.nuAno.toString());
                arrayIndices.push(obj.nuIndiceGeral);

                for (var i = 0; i < obj.colCompetitividadeDTO.length; i++) {
                    arrayAno.unshift(obj.colCompetitividadeDTO[i].nuAno.toString());
                    arrayIndices.unshift(obj.colCompetitividadeDTO[i].nuIndiceGeral);
                }

                var iw = new google.maps.InfoWindow();
                google.maps.event.addListener(iw, 'domready', function () {
                    var dataChart = {
                        chart: {
                            borderWidth: 2,
                            renderTo: document.getElementById('chart-' + obj.nuIndiceGeral),
                            zoomType: 'x',
                            type: "spline",
                            height: 250,
                            width: 400,
                            marginRight: 40
                        },
                        title: {
                            text: '',
                        },
                        xAxis: {
                            categories: arrayAno
                        },
                        yAxis: {
                            title: {
                                text: 'Índice Geral'
                            },
                            plotLines: [{
                                value: 0,
                                width: 1,
                                color: '#808080'
                            }]
                        },
                        tooltip: {
                            valueSuffix: ''
                        },
                        legend: {
                            layout: 'vertical',
                            align: 'right',
                            verticalAlign: 'middle',
                            borderWidth: 0
                        },
                        series: [{
                            name: 'Índice Geral',
                            data: arrayIndices
                        }]
                    }
                    var chart = new Highcharts.Chart(dataChart);
                });

                var contentDiv = '<div id="chart-' + obj.nuIndiceGeral + '" style="height:350px; width:380px"></div>';

                google.maps.event.addListener(polygon, 'click', function () {

                    $.ajax({
                        success: function (data) {
                            iw.setContent(content);
                            iw.setPosition(new google.maps.LatLng(obj.nuLatitude, obj.nuLongitude));
                            iw.open(map);
                        }
                    });
                });

                google.maps.event.addListener(map, 'click', function () {
                    iw.close();
                });

                google.maps.event.addListener(iw, 'closeclick', function () {

                });
            };


            $scope.atualizarTotalRegistros = function () {
                $scope.formData.totalRegistros = 0;

                if ($scope.formData.meiosHospedagem.resultado.length >= 0) {
                    $scope.formData.totalRegistros = parseInt($scope.formData.totalRegistros) + parseInt($scope.formData.meiosHospedagem.resultado.length);
                }

                if ($scope.formData.obrasInfraestrutura.resultado.length >= 0) {
                    $scope.formData.totalRegistros = parseInt($scope.formData.totalRegistros) + parseInt($scope.formData.obrasInfraestrutura.resultado.length);
                }

                if ($scope.formData.indiceCompetitividade.resultado.length >= 0) {
                    $scope.formData.totalRegistros = parseInt($scope.formData.totalRegistros) + parseInt($scope.formData.indiceCompetitividade.resultado.length);
                }

                if ($scope.formData.turismoAcessivel.resultado.length >= 0) {
                    $scope.formData.totalRegistros = parseInt($scope.formData.totalRegistros) + parseInt($scope.formData.turismoAcessivel.resultado.length);
                }

                if ($scope.formData.mapaDoTurismo.resultado.length >= 0) {
                    var totalSemNA = 0;

                    angular.forEach($scope.formData.mapaDoTurismo.resultado, function (value, key) {
                        if (value.noRegiaoTuristica != 'NA') {
                            totalSemNA = totalSemNA + 1;
                        }
                    });

                    $scope.formData.totalRegistros = parseInt($scope.formData.totalRegistros) + parseInt(totalSemNA);
                }

                if ($scope.formData.regionalizacao.resultado.length >= 0) {
                    var totalSemNA = 0;

                    angular.forEach($scope.formData.regionalizacao.resultado, function (value, key) {
                        if (value.noRegiaoTuristica != 'NA') {
                            totalSemNA = totalSemNA + 1;
                        }
                    });

                    $scope.formData.totalRegistros = parseInt($scope.formData.totalRegistros) + parseInt(totalSemNA);
                }
            };

            $scope.openInfoWindow = function (e, selectedMarker) {
                e.preventDefault();
                google.maps.event.trigger(selectedMarker, 'click');
            };

            $scope.$on("$destroy", function () {
                $rootScope.mapButton = false;
            });

            function CurrencyFormat(number) {
                var decimalplaces = 2;
                var decimalcharacter = ",";
                var thousandseparater = ".";
                number = parseFloat(number);
                var sign = number < 0 ? "-" : "";
                var formatted = new String(number.toFixed(decimalplaces));
                if (decimalcharacter.length && decimalcharacter != ".") {
                    formatted = formatted.replace(/\./, decimalcharacter);
                }
                var integer = "";
                var fraction = "";
                var strnumber = new String(formatted);
                var dotpos = decimalcharacter.length ? strnumber.indexOf(decimalcharacter) : -1;
                if (dotpos > -1) {
                    if (dotpos) {
                        integer = strnumber.substr(0, dotpos);
                    }
                    fraction = strnumber.substr(dotpos + 1);
                }
                else {
                    integer = strnumber;
                }
                if (integer) {
                    integer = String(Math.abs(integer));
                }
                while (fraction.length < decimalplaces) {
                    fraction += "0";
                }
                var temparray = new Array();
                while (integer.length > 3) {
                    temparray.unshift(integer.substr(-3));
                    integer = integer.substr(0, integer.length - 3);
                }
                temparray.unshift(integer);
                integer = temparray.join(thousandseparater);
                return sign + integer + decimalcharacter + fraction;
            }

            function drawChart(obj) {
                // Create the data table.
                var data = new google.visualization.DataTable();
                data.addColumn('string', 'Ano');
                data.addColumn('number', 'Indice');

                var array = [];
                array.push([obj.nuAno.toString(), obj.nuIndiceGeral]);

                for (var i = 0; i < obj.colCompetitividadeDTO.length; i++) {
                    array.unshift([obj.colCompetitividadeDTO[i].nuAno.toString(), obj.colCompetitividadeDTO[i].nuIndiceGeral]);
                }

                data.addRows(array);

                var node = document.createElement('div');
                node.id = "chart-" + obj.nuIndiceCompetitividade;

                var options = {
                    backgroundColor: 'white',
                    legend: 'none',
                    tooltip: {textStyle: {color: '#FF0000'}, showColorCode: true, trigger: focus},
                    crosshair: {trigger: 'both'}
                };

                var chart = new google.visualization.LineChart(node);
                chart.draw(data, options);

                document.getElementById('map-charts').appendChild(node);
            }

            function drawNewChart(obj) {
                var node = document.createElement('div');
                node.id = "chart-" + obj.nuIndiceCompetitividade;
                document.getElementById('map-charts').appendChild(node);

                var arrayAno = [];
                var arrayIndices = [];
                arrayAno.push(obj.nuAno.toString());
                arrayIndices.push(obj.nuIndiceGeral);

                for (var i = 0; i < obj.colCompetitividadeDTO.length; i++) {
                    arrayAno.push(obj.colCompetitividadeDTO[i].nuAno.toString());
                    arrayIndices.push(obj.colCompetitividadeDTO[i].nuIndiceGeral);
                }

                $('#chart-' + obj.nuIndiceCompetitividade).highcharts({
                    chart: {
                        type: 'line'
                    },
                    title: '',
                    xAxis: {
                        categories: arrayAno
                    },
                    plotOptions: {
                        line: {
                            dataLabels: {
                                enabled: true
                            },
                            enableMouseTracking: false
                        }
                    },
                    series: [{
                        name: 'Indice',
                        data: arrayIndices
                    }]
                });
            }

        }]);

    google.load('visualization', '1.0', {'packages': ['corechart']});

})();