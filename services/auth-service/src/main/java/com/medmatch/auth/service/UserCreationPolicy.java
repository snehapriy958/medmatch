package com.medmatch.auth.service;

import com.medmatch.auth.entity.RoleType;
import com.medmatch.auth.entity.User;
import com.medmatch.auth.exception.ResourceNotFoundException;
import com.medmatch.auth.repository.UserRepository;
import java.util.UUID;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

/**
 * Shared authorization and actor-attribution helper for user provisioning flows.
 * Ensures non-SYSTEM_ADMIN callers (e.g. HOSPITAL_ADMIN) cannot create users
 * outside their own hospital or assign the SYSTEM_ADMIN role.
 */
final class UserCreationPolicy {

    private UserCreationPolicy() {
    }

    static UUID assertAuthorizedAndResolveActorId(
            UserRepository userRepository,
            UUID targetHospitalId,
            RoleType targetRole
    ) {
        Authentication authentication = SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null
                || !authentication.isAuthenticated()
                || "anonymousUser".equals(authentication.getPrincipal())) {
            return null;
        }

        boolean isSystemAdmin = authentication.getAuthorities().stream()
                .anyMatch(authority -> "ROLE_SYSTEM_ADMIN".equals(authority.getAuthority()));

        User actingUser = userRepository.findByEmail(authentication.getName())
                .orElse(null);

        if (!isSystemAdmin) {
            if (targetRole == RoleType.SYSTEM_ADMIN) {
                throw new AccessDeniedException(
                        "Only SYSTEM_ADMIN can assign SYSTEM_ADMIN role"
                );
            }
            if (actingUser == null) {
                throw new ResourceNotFoundException("Current user not found");
            }
            if (!actingUser.getHospital().getId().equals(targetHospitalId)) {
                throw new AccessDeniedException(
                        "Cannot create user in another hospital"
                );
            }
        }

        return actingUser != null ? actingUser.getId() : null;
    }
}
