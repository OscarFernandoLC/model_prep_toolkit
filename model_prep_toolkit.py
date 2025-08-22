bl_info = {
    "name": "Model Prep Toolkit",
    "author": "Oscar + ChatGPT",
    "version": (1, 3),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar > Overhang",
    "description": "Preparación de modelos: detección de overhang, alineación y ajustes de unidades",
    "category": "Mesh",
}

import bpy
import bmesh
import math
from bpy.types import Operator, Panel, PropertyGroup
from mathutils import Vector

# --- Propiedades ---
class OverhangProperties(PropertyGroup):
    faces_overhang_count: bpy.props.IntProperty(default=0)
    faces_overhang_indices: bpy.props.CollectionProperty(type=bpy.types.PropertyGroup)

# --- Operadores de Overhang ---
class MESH_OT_check_overhang(Operator):
    bl_idname = "mesh.check_overhang"
    bl_label = "Check Overhang"

    def execute(self, context):
        obj = context.active_object
        props = context.scene.overhang_props

        if obj is None or obj.type != 'MESH':
            self.report({'ERROR'}, "Selecciona un objeto malla")
            return {'CANCELLED'}

        if context.mode == 'EDIT_MESH':
            bm = bmesh.from_edit_mesh(obj.data)
        else:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bm.normal_update()

        down = Vector((0, 0, -1))
        fixed_angle_deg = 45.0
        max_angle_rad = math.radians(fixed_angle_deg)
        threshold = math.pi / 2 - max_angle_rad

        faces_overhang = []
        for face in bm.faces:
            angle = down.angle(face.normal)
            if angle < threshold:
                faces_overhang.append(face.index)

        if context.mode != 'EDIT_MESH':
            bm.free()

        props.faces_overhang_count = len(faces_overhang)
        props.faces_overhang_indices.clear()
        for i in faces_overhang:
            item = props.faces_overhang_indices.add()
            item["index"] = i

        self.report({'INFO'}, f"Caras con overhang: {len(faces_overhang)}")
        return {'FINISHED'}


class MESH_OT_select_overhang_faces(Operator):
    bl_idname = "mesh.select_overhang_faces"
    bl_label = "Seleccionar Caras Overhang"

    def execute(self, context):
        obj = context.active_object
        props = context.scene.overhang_props

        if obj is None or obj.type != 'MESH':
            self.report({'ERROR'}, "Selecciona un objeto malla")
            return {'CANCELLED'}

        if context.mode != 'EDIT_MESH':
            self.report({'ERROR'}, "Debes estar en modo edición")
            return {'CANCELLED'}

        bm = bmesh.from_edit_mesh(obj.data)
        bm.faces.ensure_lookup_table()
        for f in bm.faces:
            f.select = False

        for item in props.faces_overhang_indices:
            idx = item.get("index", -1)
            if 0 <= idx < len(bm.faces):
                bm.faces[idx].select = True

        bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
        return {'FINISHED'}

# --- Alinear a XY ---
class MESH_OT_align_to_xy(Operator):
    bl_idname = "mesh.align_to_xy"
    bl_label = "Alinear XY"
    bl_description = "Rota el objeto para que las caras seleccionadas queden paralelas al plano XY"

    def execute(self, context):
        from mathutils import Vector

        for obj in context.selected_objects:
            if context.mode == 'EDIT_MESH':
                bm = bmesh.from_edit_mesh(obj.data)
                faces = [f for f in bm.faces if f.select]
            else:
                faces = [f for f in obj.data.polygons if f.select]

            if not faces:
                continue

            normal = Vector((0.0, 0.0, 0.0))
            for face in faces:
                normal += face.normal
            normal = normal.normalized()
            normal.rotate(obj.matrix_world)

            offset = normal.rotation_difference(Vector((0.0, 0.0, -1.0)))
            obj.matrix_world = offset.to_matrix().to_4x4() @ obj.matrix_world

        return {'FINISHED'}

# --- Alinear al Centro personalizado ---
class MESH_OT_align_to_center_custom(Operator):
    bl_idname = "mesh.align_to_center_custom"
    bl_label = "Alinear al Centro"
    bl_description = "Mueve el origen al centro de la selección (vértice, cara o arista) y lleva el objeto al centro del mundo"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        obj = context.object

        if obj is None or obj.type != 'MESH':
            self.report({'ERROR'}, "Selecciona un objeto tipo malla")
            return {'CANCELLED'}

        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.ensure_lookup_table()

        selected_verts = [v.co for v in bm.verts if v.select]

        if not selected_verts:
            self.report({'ERROR'}, "No hay vértices seleccionados")
            return {'CANCELLED'}

        # Calcular centro de los vértices seleccionados
        local_center = sum(selected_verts, Vector()) / len(selected_verts)
        world_center = obj.matrix_world @ local_center

        bpy.ops.object.mode_set(mode='OBJECT')

        # Guardar la posición original del cursor
        old_cursor = context.scene.cursor.location.copy()
        context.scene.cursor.location = world_center

        # Mover origen al centro de la selección
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')

        # Restaurar cursor
        context.scene.cursor.location = old_cursor

        # Mover el objeto al centro del mundo
        delta = Vector((0, 0, 0)) - obj.location
        obj.location += delta

        return {'FINISHED'}
        
    
#Clases de Unidades de Escena
class SCENE_OT_set_units_mm(Operator):
    bl_idname = "scene.set_units_mm"
    bl_label = "Milímetros"

    def execute(self, context):
        scene = context.scene
        scene.unit_settings.system = 'METRIC'
        scene.unit_settings.scale_length = 0.001
        scene.unit_settings.length_unit = 'MILLIMETERS'
        self.set_grid_scale(0.001)
        return {'FINISHED'}

    def set_grid_scale(self, scale_value):
        for area in bpy.context.window.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.overlay.grid_scale = scale_value

class SCENE_OT_set_units_cm(Operator):
    bl_idname = "scene.set_units_cm"
    bl_label = "Centímetros"

    def execute(self, context):
        scene = context.scene
        scene.unit_settings.system = 'METRIC'
        scene.unit_settings.scale_length = 0.01
        scene.unit_settings.length_unit = 'CENTIMETERS'
        self.set_grid_scale(0.01)
        return {'FINISHED'}

    def set_grid_scale(self, scale_value):
        for area in bpy.context.window.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.overlay.grid_scale = scale_value

class SCENE_OT_set_units_m(Operator):
    bl_idname = "scene.set_units_m"
    bl_label = "Metros"

    def execute(self, context):
        scene = context.scene
        scene.unit_settings.system = 'METRIC'
        scene.unit_settings.scale_length = 1.0
        scene.unit_settings.length_unit = 'METERS'
        self.set_grid_scale(1.0)
        return {'FINISHED'}

    def set_grid_scale(self, scale_value):
        for area in bpy.context.window.screen.areas:
            if area.type == 'VIEW_3D':
                for space in area.spaces:
                    if space.type == 'VIEW_3D':
                        space.overlay.grid_scale = scale_value
    



# --- Panel UI ---
class VIEW3D_PT_overhang_panel(Panel):
    bl_label = "Prep Toolkit"
    bl_idname = "VIEW3D_PT_overhang_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Overhang"

    def draw(self, context):
        layout = self.layout
        props = context.scene.overhang_props

        layout.label(text="Overhang")
        layout.operator("mesh.check_overhang", text="Detectar Overhang", icon="MOD_SIMPLIFY")
        layout.label(text="(Ángulo fijo: 45°)")

        if props.faces_overhang_count > 0:
            layout.label(text=f"Overhang Faces: {props.faces_overhang_count}")
            layout.operator("mesh.select_overhang_faces", icon="RESTRICT_SELECT_OFF")

        layout.separator()
        layout.label(text="Alinear objeto")
        layout.operator("mesh.align_to_xy", text="Alinear XY", icon="AXIS_TOP")
        layout.operator("mesh.align_to_center_custom", text="Alinear al Centro", icon="CURSOR")
        #Unidades 
        layout.separator()
        layout.label(text="Unidades de Escena")

        row = layout.row(align=True)
        row.operator("scene.set_units_mm", text="MM")
        row.operator("scene.set_units_cm", text="CM")
        row.operator("scene.set_units_m", text="M")
# --- Registro ---
classes = (
    OverhangProperties,
    MESH_OT_check_overhang,
    MESH_OT_select_overhang_faces,
    MESH_OT_align_to_xy,
    MESH_OT_align_to_center_custom,
    VIEW3D_PT_overhang_panel,
    SCENE_OT_set_units_mm,
    SCENE_OT_set_units_cm,
    SCENE_OT_set_units_m,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.overhang_props = bpy.props.PointerProperty(type=OverhangProperties)

def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    del bpy.types.Scene.overhang_props

if __name__ == "__main__":
    register()
