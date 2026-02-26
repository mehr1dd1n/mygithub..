from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Faqat owner o'zgartira oladi, boshqalar faqat o'qiy oladi"""

    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any request
        if request.method in permissions.SAFE_METHODS:
            return True

        # Write permissions are only allowed to the owner
        return obj.owner == request.user


class IsRepositoryOwner(permissions.BasePermission):
    """Faqat repository owner"""

    def has_object_permission(self, request, view, obj):
        return obj.owner == request.user


class CanAccessRepository(permissions.BasePermission):
    """Repository ga kirish ruxsati"""

    def has_object_permission(self, request, view, obj):
        # Public repository - hamma o'qiy oladi
        if not obj.is_private:
            return True

        # Private repository - faqat owner
        return obj.owner == request.user


class IsAuthenticatedAndOwner(permissions.BasePermission):
    """Faqat authenticated va owner"""

    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        return obj.owner == request.user