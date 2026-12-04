(function(angular, undefined) {
    "use strict";

var Api = angular.module("Core.Api", []);
	
//	Api.factory('authInterceptor', function($rootScope, $q, $window) {
//		return {
//			request : function(config) {
//				config.headers = config.headers || {};
//				if ($window.sessionStorage.token) {
//					config.headers.Authorization = $window.sessionStorage.token;
//				}
//				$('#loading').hide();
//				
//				return config;
//			},
//			response : function(response) {
//				if (response.status === 401) {
//					$location.path('/');
//				}
//				$('#loading').hide();
//				
//				return response || $q.when(response);
//			}
//		};
//	});
//	
//	Api.config(function($httpProvider) {
//		$httpProvider.interceptors.push('authInterceptor');
//		
//		var spinnerFunction = function (data, headersGetter) {
//	        $('#loading').show();
//	        return data;
//	    };
//	    $httpProvider.defaults.transformRequest.push(spinnerFunction);
//	});

})(angular);
