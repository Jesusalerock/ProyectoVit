import pandas as pd
import streamlit as st

from auth_manager import (
    delete_user,
    is_public_registration_allowed,
    list_users,
    register_user,
    reset_user_password,
    set_public_registration,
    set_user_active,
    update_user_role,
)


def render_admin_panel(current_user):
    """Panel completo de administración (solo visible para usuarios con rol 'admin')."""
    if not current_user or current_user.get("role") != "admin":
        st.error("🔒 Acceso restringido: se requiere rol de Administrador.")
        return

    is_dark = st.session_state.get("vit_dark_mode", False)
    card_bg = "#131E32" if is_dark else "#E8EEF5"
    card_border = "#1E293B" if is_dark else "#C4D0DF"
    title_color = "#F8FAFC" if is_dark else "#0B2545"
    desc_color = "#94A3B8" if is_dark else "#475569"

    st.markdown(f"""
    <div class="vit-section-card" style="background-color: {card_bg} !important; border: 1px solid {card_border} !important; border-radius: 8px; padding: 14px 18px; margin-bottom: 16px;">
        <div class="vit-section-title" style="color: {title_color} !important; font-weight: 700; font-size: 0.95rem;">🛡️ Panel de Administración de Usuarios y Control de Acceso</div>
        <div class="vit-section-desc" style="color: {desc_color} !important; font-size: 0.8rem; margin-top: 2px;">
            Gestiona cuentas de analistas, roles, contraseñas y la política de auto-registro público del ecosistema QA.
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 1. Política de auto-registro público
    st.markdown("##### 🔐 Política de Registro Público")
    public_reg_current = is_public_registration_allowed()
    new_public_reg = st.toggle(
        "Permitir auto-registro público en la pantalla de Login",
        value=public_reg_current,
        key="adm_allow_public_reg",
        help="Desactivado (recomendado): solo los administradores pueden crear cuentas nuevas.",
    )
    if new_public_reg != public_reg_current:
        set_public_registration(new_public_reg)
        st.success(
            "🔓 Auto-registro público habilitado."
            if new_public_reg
            else "🔒 Auto-registro público deshabilitado: solo administradores pueden crear cuentas."
        )
        st.rerun()

    if public_reg_current:
        st.caption("ℹ️ Estado actual: cualquier persona con acceso a la red puede crear una cuenta de analista.")
    else:
        st.caption("🛡️ Estado actual: modo corporativo cerrado. Solo los administradores pueden registrar nuevos usuarios.")

    st.markdown("---")

    # 2. Crear nueva cuenta
    st.markdown("##### ➕ Crear Nueva Cuenta de Usuario")
    with st.form("adm_create_user_form", clear_on_submit=True):
        c1, c2, c3 = st.columns([2, 1.5, 1])
        with c1:
            new_full_name = st.text_input("Nombre Completo", placeholder="ej. María Pérez")
        with c2:
            new_username = st.text_input("Usuario", placeholder="ej. maria.qa")
        with c3:
            new_role = st.selectbox("Rol", options=["analyst", "admin"], format_func=lambda r: "Administrador" if r == "admin" else "Analista QA")

        c4, c5, c6 = st.columns([2, 1.5, 1.5])
        with c4:
            new_email = st.text_input("Correo Corporativo", placeholder="ej. mperez@vit.gob.ve")
        with c5:
            new_pass = st.text_input("Contraseña Inicial", type="password", placeholder="Mínimo 6 caracteres")
        with c6:
            new_pass2 = st.text_input("Confirmar Contraseña", type="password", placeholder="Repite la contraseña")

        create_clicked = st.form_submit_button("Crear Usuario y Workspace Aislado", type="primary", use_container_width=True)

    if create_clicked:
        if new_pass != new_pass2:
            st.error("❌ Las contraseñas no coinciden.")
        else:
            ok, msg, _ = register_user(new_username, new_full_name, new_email, new_pass, role=new_role)
            if ok:
                st.success(f"✅ {msg}")
                st.rerun()
            else:
                st.error(f"❌ {msg}")

    st.markdown("---")

    # 3. Directorio y gestión de usuarios existentes
    st.markdown("##### 👥 Directorio y Gestión de Cuentas")
    users = list_users()
    df_users = pd.DataFrame([
        {
            "ID": u["id"],
            "Usuario": f"@{u['username']}",
            "Nombre": u["full_name"],
            "Correo": u["email"],
            "Rol": "ADMIN" if u["role"] == "admin" else "ANALISTA QA",
            "Estado": "🟢 Activo" if u["is_active"] else "🔴 Desactivado",
            "Creado (UTC)": u["created_at"],
        }
        for u in users
    ])
    st.dataframe(df_users, use_container_width=True, hide_index=True)

    if not users:
        return

    user_by_id = {u["id"]: u for u in users}
    selected_id = st.selectbox(
        "Seleccionar usuario a gestionar:",
        options=[u["id"] for u in users],
        format_func=lambda uid: (
            f"@{user_by_id[uid]['username']} — {user_by_id[uid]['full_name']} "
            f"({'ADMIN' if user_by_id[uid]['role'] == 'admin' else 'ANALISTA QA'})"
            + (" [TÚ]" if uid == current_user["id"] else "")
        ),
        key="adm_selected_user_id",
    )
    target = user_by_id[selected_id]
    is_self = target["id"] == current_user["id"]

    col_role, col_pwd, col_del = st.columns(3)

    # Columna 1: Rol y Activación
    with col_role:
        st.markdown("###### 🎭 Rol y Estado")
        role_idx = 0 if target["role"] == "analyst" else 1
        chosen_role = st.selectbox(
            "Asignar rol:",
            options=["analyst", "admin"],
            index=role_idx,
            format_func=lambda r: "Administrador" if r == "admin" else "Analista QA",
            key=f"adm_role_sel_{target['id']}",
            disabled=is_self,
        )
        if st.button("💾 Guardar Rol", key=f"adm_role_btn_{target['id']}", use_container_width=True, disabled=is_self):
            ok, msg = update_user_role(target["id"], chosen_role, acting_user_id=current_user["id"])
            if ok:
                st.success(f"✅ {msg}")
                st.rerun()
            else:
                st.error(f"❌ {msg}")

        toggle_label = "🔴 Desactivar Cuenta" if target["is_active"] else "🟢 Reactivar Cuenta"
        if st.button(toggle_label, key=f"adm_active_btn_{target['id']}", use_container_width=True, disabled=is_self):
            ok, msg = set_user_active(target["id"], not target["is_active"], acting_user_id=current_user["id"])
            if ok:
                st.success(f"✅ {msg}")
                st.rerun()
            else:
                st.error(f"❌ {msg}")

        if is_self:
            st.caption("ℹ️ Por seguridad no puedes degradar ni desactivar tu propia cuenta.")

    # Columna 2: Restablecer contraseña
    with col_pwd:
        st.markdown("###### 🔑 Restablecer Contraseña")
        with st.form(f"adm_reset_pwd_form_{target['id']}", clear_on_submit=True):
            rp1 = st.text_input("Nueva contraseña", type="password", placeholder="Mínimo 6 caracteres")
            rp2 = st.text_input("Confirmar nueva contraseña", type="password", placeholder="Repite la contraseña")
            rp_submit = st.form_submit_button("Actualizar Contraseña", use_container_width=True)

        if rp_submit:
            if rp1 != rp2:
                st.error("❌ Las contraseñas no coinciden.")
            else:
                ok, msg = reset_user_password(target["id"], rp1)
                if ok:
                    st.success(f"✅ {msg}")
                else:
                    st.error(f"❌ {msg}")

    # Columna 3: Eliminar usuario
    with col_del:
        st.markdown("###### 🗑️ Eliminar Cuenta")
        remove_ws = st.checkbox(
            "Borrar también su carpeta de workspace",
            value=True,
            key=f"adm_del_ws_{target['id']}",
            disabled=is_self,
        )
        confirm_del = st.checkbox(
            f"Confirmo eliminar a @{target['username']}",
            value=False,
            key=f"adm_del_confirm_{target['id']}",
            disabled=is_self,
        )
        if st.button(
            "🗑️ Eliminar Permanentemente",
            key=f"adm_del_btn_{target['id']}",
            use_container_width=True,
            disabled=is_self or not confirm_del,
        ):
            ok, msg = delete_user(target["id"], acting_user_id=current_user["id"], remove_workspace=remove_ws)
            if ok:
                st.success(f"✅ {msg}")
                st.rerun()
            else:
                st.error(f"❌ {msg}")
        if is_self:
            st.caption("ℹ️ No puedes eliminar tu propia cuenta activa.")
