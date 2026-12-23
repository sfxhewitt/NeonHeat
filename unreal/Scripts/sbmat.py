"""A few lines of glue over Unreal's material editor, so a material reads as a list of inputs and one block of HLSL."""
import unreal as ue

LIB = ue.MaterialEditingLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
EAL = ue.EditorAssetLibrary
P = ue.MaterialProperty


def fresh(name, folder, cls, factory):
    path = f'{folder}/{name}'
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    return TOOLS.create_asset(name, folder, cls, factory)


class Mat:
    def __init__(self, name, folder='/Game/Slowburn/Materials', **props):
        self.m = fresh(name, folder, ue.Material, ue.MaterialFactoryNew())
        self.y = 0
        for k, v in props.items():
            self.m.set_editor_property(k, v)

    def node(self, cls, x=-900, **props):
        n = LIB.create_material_expression(self.m, cls, x, self.y)
        self.y += 140
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, name, v):
        return self.node(ue.MaterialExpressionScalarParameter, parameter_name=name, default_value=v)

    def vector(self, name, v):
        return self.node(ue.MaterialExpressionVectorParameter, parameter_name=name, default_value=ue.LinearColor(*v))

    def texture(self, name, tex, linear=False):
        n = self.node(ue.MaterialExpressionTextureObjectParameter, parameter_name=name)
        n.set_editor_property('texture', tex)
        n.set_editor_property('sampler_type', ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if linear else ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
        return n

    def uv(self, i=0):
        return self.node(ue.MaterialExpressionTextureCoordinate, coordinate_index=i)

    def shared(self, collection, name):
        return self.node(ue.MaterialExpressionCollectionParameter, collection=collection, parameter_name=name)

    def custom(self, code, inputs, out=ue.CustomMaterialOutputType.CMOT_FLOAT3, more=()):
        """inputs: {name: node or (node, output name)}; more: [(name, CustomMaterialOutputType)]"""
        c = self.node(ue.MaterialExpressionCustom, x=-300, code=code, output_type=out, description='slowburn')
        pins = []
        for k in inputs:
            p = ue.CustomInput()
            p.set_editor_property('input_name', k)
            pins.append(p)
        c.set_editor_property('inputs', pins)
        outs = []
        for k, t in more:
            o = ue.CustomOutput()
            o.set_editor_property('output_name', k)
            o.set_editor_property('output_type', t)
            outs.append(o)
        if outs:
            c.set_editor_property('additional_outputs', outs)
        for k, n in inputs.items():
            n, pin = n if isinstance(n, tuple) else (n, '')
            if not LIB.connect_material_expressions(n, pin, c, k):
                ue.log_error(f'slowburn: could not connect {k} in {self.m.get_name()}')
        return c

    def to(self, node, pin, prop):
        if not LIB.connect_material_property(node, pin, prop):
            ue.log_error(f'slowburn: could not connect {pin or "result"} to {prop} in {self.m.get_name()}')

    def use(self, *usages):
        for u in usages:
            LIB.set_material_usage(self.m, u)

    def done(self):
        LIB.recompile_material(self.m)
        EAL.save_loaded_asset(self.m)
        return self.m


def instance(name, parent, folder='/Game/Slowburn/Materials', tex=None, scalar=None, vector=None):
    i = fresh(name, folder, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    LIB.set_material_instance_parent(i, parent)
    for k, v in (tex or {}).items():
        LIB.set_material_instance_texture_parameter_value(i, k, v)
    for k, v in (scalar or {}).items():
        LIB.set_material_instance_scalar_parameter_value(i, k, v)
    for k, v in (vector or {}).items():
        LIB.set_material_instance_vector_parameter_value(i, k, ue.LinearColor(*v))
    LIB.update_material_instance(i)
    EAL.save_loaded_asset(i)
    return i
