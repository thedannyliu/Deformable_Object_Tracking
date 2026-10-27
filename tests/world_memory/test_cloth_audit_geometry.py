from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.cloth_counterfactual_audit import box_hits,triangle_hidden


def test_independent_ray_proof_handles_box_parallel_and_incident_mesh_faces():
    camera=np.array([0.,0.,2.]);points=np.array([[0.,0.,0.],[3.,0.,0.],[0.,0.,1.8]])
    np.testing.assert_array_equal(box_hits(camera,points,np.array([0.,0.,1.]),np.array([.2,.2,.1])),[True,False,False])
    vertices=np.array([[-1.,-1.,1.],[1.,-1.,1.],[0.,1.,1.],[0.,0.,0.]])
    triangles=np.array([[0,1,2]])
    np.testing.assert_array_equal(triangle_hidden(camera,vertices[[3,2]],vertices,triangles,[3,2]),[True,False])
