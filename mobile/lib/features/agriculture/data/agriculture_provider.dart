import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../../../../core/network/api_client.dart';
import '../../../../core/network/paginated_response.dart';
import '../../../../core/constants/app_constants.dart';
import '../../../../core/cache/local_cache.dart';
import '../../auth/data/auth_provider.dart';
import 'models/crop.dart';

class AgricultureRepository {
  final ApiClient _apiClient;

  AgricultureRepository(this._apiClient);

  /// Récupère les cultures paginées en supportant le format DRF ({count, next, results})
  /// ainsi que le format liste historique ([...]).
  Future<PaginatedResponse<Crop>> getCropsPaginated({int? page, int? pageSize}) async {
    final Map<String, dynamic> queryParams = {};
    if (page != null) queryParams['page'] = page;
    if (pageSize != null) queryParams['page_size'] = pageSize;

    final prefs = await SharedPreferences.getInstance();
    final userId = await _apiClient.getUserId();
    final cache = LocalCache(prefs, userId);
    final cacheKey = 'crops_page_$page';

    try {
      final response = await _apiClient.get(
        AppConstants.cropsEndpoint,
        queryParams: queryParams.isNotEmpty ? queryParams : null,
      );

      if (response.statusCode == 200) {
        if (page == null || page == 1) {
          await cache.write(cacheKey, response.data);
        }
        return PaginatedResponse<Crop>.fromData(
          response.data,
          (json) => Crop.fromJson(json),
        );
      } else {
        throw Exception('Erreur lors du chargement des cultures (${response.statusCode})');
      }
    } on DioException catch (e) {
      if (e.type == DioExceptionType.connectionTimeout || 
          e.type == DioExceptionType.connectionError ||
          e.type == DioExceptionType.receiveTimeout) {
        if (page == null || page == 1) {
          final cachedEntry = await cache.read(cacheKey);
          if (cachedEntry != null) {
            final paginated = PaginatedResponse<Crop>.fromData(
              cachedEntry.data,
              (json) => Crop.fromJson(json),
            );
            // On signale que ça vient du cache
            return PaginatedResponse<Crop>(
              count: paginated.count,
              next: paginated.next,
              previous: paginated.previous,
              results: paginated.results,
              isFromCache: true,
              cachedAt: cachedEntry.cachedAt,
            );
          }
        }
      }
      rethrow;
    }
  }

  Future<List<Crop>> getCrops() async {
    final paginated = await getCropsPaginated();
    return paginated.results;
  }

  Future<void> _clearCropsCache() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final userId = await _apiClient.getUserId();
      final cache = LocalCache(prefs, userId);
      await cache.delete('crops_page_null');
      await cache.delete('crops_page_1');
    } catch (_) {}
  }

  Future<void> addCrop(Map<String, dynamic> cropData) async {
    final response = await _apiClient.post(
      AppConstants.cropsEndpoint,
      data: cropData,
    );
    
    if (response.statusCode != 201 && response.statusCode != 200 && response.statusCode != 202) {
      throw Exception('Erreur lors de l\'ajout de la culture');
    }
    await _clearCropsCache();
  }

  Future<void> updateCrop(String cropId, Map<String, dynamic> cropData) async {
    final response = await _apiClient.patch(
      '${AppConstants.cropsEndpoint}$cropId/',
      data: cropData,
    );
    
    if (response.statusCode != 200 && response.statusCode != 204 && response.statusCode != 202) {
      throw Exception('Erreur lors de la mise à jour de la culture');
    }
    await _clearCropsCache();
  }

  Future<void> deleteCrop(String cropId) async {
    final response = await _apiClient.delete(
      '${AppConstants.cropsEndpoint}$cropId/',
    );
    
    if (response.statusCode != 204 && response.statusCode != 200 && response.statusCode != 202) {
      throw Exception('Erreur lors de la suppression de la culture');
    }
    await _clearCropsCache();
  }

  /// Ajoute une activité (arrosage, engrais, traitement…) à une culture.
  /// Si un coût est indiqué, le serveur crée la dépense correspondante dans les finances.
  Future<void> addActivity({
    required String cropId,
    required String type,
    required String date,
    String description = '',
    double? cost,
  }) async {
    final effectiveDesc = description.trim().isNotEmpty ? description.trim() : 'Intervention enregistrée';
    final response = await _apiClient.post(
      '/agriculture/activities/',
      data: {
        'crop': cropId,
        'activity_type': type,
        'description': effectiveDesc,
        'date': date,
        if (cost != null && cost > 0) 'cost': cost,
        // Un travail daté d'aujourd'hui ou d'avant est déjà fait : il n'est pas « à faire » à l'accueil
        if (date.compareTo(DateTime.now().toIso8601String().substring(0, 10)) <= 0)
          'done_at': DateTime.now().toUtc().toIso8601String(),
      },
    );
    if (response.statusCode != 201 && response.statusCode != 200 && response.statusCode != 202) {
      throw Exception('Activite non enregistree');
    }
  }

  Future<Map<String, dynamic>> harvestCrop(
    String cropId, {
    required double quantity,
    String unit = 'kg',
    String? date,
    String? notes,
  }) async {
    final response = await _apiClient.post(
      '${AppConstants.cropsEndpoint}$cropId/harvest/',
      data: {
        'quantity': quantity,
        'unit': unit,
        if (date != null) 'date': date,
        if (notes != null && notes.isNotEmpty) 'notes': notes,
      },
    );

    if (response.statusCode != 200 && response.statusCode != 201 && response.statusCode != 202) {
      throw Exception('Erreur lors de l\'enregistrement de la récolte (${response.statusCode})');
    }

    await _clearCropsCache();

    return response.data is Map<String, dynamic>
        ? response.data as Map<String, dynamic>
        : {};
  }
}

// Fournit l'instance de AgricultureRepository
final agricultureRepositoryProvider = Provider<AgricultureRepository>((ref) {
  final apiClient = ref.watch(apiClientProvider);
  return AgricultureRepository(apiClient);
});

/// Notifier gérant la pagination des cultures avec chargement progressif
class CropsPaginationNotifier extends StateNotifier<PaginatedState<Crop>> {
  final AgricultureRepository _repository;

  CropsPaginationNotifier(this._repository) : super(const PaginatedState<Crop>()) {
    loadInitial();
  }

  Future<void> loadInitial() async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final response = await _repository.getCropsPaginated(page: 1, pageSize: 20);
      state = state.copyWith(
        items: response.results,
        isLoading: false,
        currentPage: 1,
        hasMore: response.hasMore,
        isFromCache: response.isFromCache,
        cachedAt: response.cachedAt,
        clearError: true,
      );
    } catch (e) {
      state = state.copyWith(
        isLoading: false,
        error: e.toString(),
      );
    }
  }

  Future<void> loadMore() async {
    if (state.isLoading || state.isLoadingMore || !state.hasMore) return;
    state = state.copyWith(isLoadingMore: true);
    try {
      final nextPage = state.currentPage + 1;
      final response = await _repository.getCropsPaginated(page: nextPage, pageSize: 20);
      state = state.copyWith(
        items: [...state.items, ...response.results],
        isLoadingMore: false,
        currentPage: nextPage,
        hasMore: response.hasMore,
      );
    } catch (e) {
      state = state.copyWith(
        isLoadingMore: false,
        error: e.toString(),
      );
    }
  }

  Future<void> refresh() async {
    await loadInitial();
  }
}

final cropsPaginationNotifierProvider =
    StateNotifierProvider.autoDispose<CropsPaginationNotifier, PaginatedState<Crop>>((ref) {
  final repo = ref.watch(agricultureRepositoryProvider);
  return CropsPaginationNotifier(repo);
});

// Récupère la liste des cultures (rétro-compatible)
final cropsProvider = FutureProvider.autoDispose<List<Crop>>((ref) async {
  final repository = ref.watch(agricultureRepositoryProvider);
  return repository.getCrops();
});

