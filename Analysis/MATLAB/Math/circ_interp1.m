function vq = circ_interp1(x,v,xq,tol)
    v = unwrap(v,tol);
    vq = interp1(x,v,xq);
    vq = rewrap(vq,tol);
end